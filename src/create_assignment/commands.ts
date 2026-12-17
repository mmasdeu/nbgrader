import { JupyterFrontEnd, JupyterFrontEndPlugin } from '@jupyterlab/application';
import { ICommandPalette } from '@jupyterlab/apputils';
import { ICellModel } from '@jupyterlab/cells';
import { INotebookTracker, NotebookPanel } from '@jupyterlab/notebook';

import { CellModel, ToolData } from './create_assignment_model';
import { TYPE_HELP, TYPE_LABELS } from './badge';
import { suggestId } from './ids';
import { DEFAULT_TESTS, joinQuestion, splitQuestion } from './question';
import { idCells } from './lint_model';
import { notebookChoiceLanguage } from './choice';
import { ITemplateCell, QuestionKind, questionTemplate, wrapHiddenTests, wrapSolution } from './snippets';

export const COMMANDS_PLUGIN_ID = '@jupyter/nbgrader:create-assignment-commands';

export const commandIDs = {
  wrapSolution: 'nbgrader:wrap-solution',
  wrapHiddenTests: 'nbgrader:wrap-hidden-tests',
  addAutogradedQuestion: 'nbgrader:add-autograded-question',
  addWrittenQuestion: 'nbgrader:add-written-question',
  addChoiceQuestion: 'nbgrader:add-choice-question',
  addTask: 'nbgrader:add-task'
};

/** Commands that set the nbgrader type of the active cell. */
const typeCommandIDs: { [type: string]: string } = {
  '': 'nbgrader:set-type-none',
  question: 'nbgrader:set-type-question',
  solution: 'nbgrader:set-type-solution',
  tests: 'nbgrader:set-type-tests',
  manual: 'nbgrader:set-type-manual',
  task: 'nbgrader:set-type-task',
  readonly: 'nbgrader:set-type-readonly'
};

const CATEGORY = 'Nbgrader';

function language(panel: NotebookPanel): string | null {
  const kernelspec = panel.model?.getMetadata('kernelspec') as any;
  return kernelspec?.language ?? null;
}

/** Set the nbgrader type of a cell, keeping its ID and points when it has them. */
function setType(panel: NotebookPanel, cell: ICellModel, type: ToolData['type'], points: number): void {
  if (type === 'question' && cell.type === 'code' && splitQuestion(cell.sharedModel.getSource()) === null) {
    // the answer and its tests are one cell: it needs a tests part
    cell.sharedModel.setSource(joinQuestion(cell.sharedModel.getSource(), DEFAULT_TESTS, language(panel)));
  }
  const old = CellModel.getNbgraderData(cell);
  const data = new ToolData();
  data.type = type;
  const cells = Array.from(panel.model!.cells);
  data.id = old?.getGradeId() || suggestId(idCells(cells), cells.indexOf(cell), type);
  data.points = old?.isGradable() ? old.getPoints() : points;
  CellModel.setNbgraderData(CellModel.newNbgraderData(data), cell);
}

/**
 * Wrap the selected lines of the active cell (or the whole cell, if nothing is
 * selected) in a pair of delimiters, and make the cell the right type of
 * nbgrader cell if it is not one yet.
 */
function wrapActiveCell(panel: NotebookPanel, hiddenTests: boolean): void {
  const active = panel.content.activeCell;
  if (!active) {
    return;
  }
  const model = active.model;
  // hidden tests only make sense in code cells; solutions can be written text, too
  if (model.type === 'raw' || (hiddenTests && model.type !== 'code')) {
    return;
  }

  let first: number | null = null;
  let last: number | null = null;
  const selection = active.editor?.getSelection();
  if (selection) {
    const [start, end] = [selection.start, selection.end].sort(
      (a, b) => a.line - b.line || a.column - b.column
    );
    if (start.line !== end.line || start.column !== end.column) {
      first = start.line;
      // a selection that ends at the very start of a line does not include that line
      last = end.column === 0 && end.line > start.line ? end.line - 1 : end.line;
    }
  }

  const source = model.sharedModel.getSource();
  const lang = language(panel);
  model.sharedModel.setSource(
    hiddenTests ? wrapHiddenTests(source, first, last, lang) : wrapSolution(source, first, last, lang, model.type === 'markdown')
  );

  // a cell without nbgrader settings becomes the matching nbgrader cell
  if (!CellModel.getNbgraderData(model)) {
    if (hiddenTests) {
      setType(panel, model, 'tests', 1);
    } else {
      // a code answer is an autograded question: the answer and its tests in one cell
      setType(panel, model, model.type === 'code' ? 'question' : 'manual', 1);
    }
  }
}

/** Insert the cells of a question template below the active cell. */
function addQuestion(panel: NotebookPanel, kind: QuestionKind): void {
  const notebook = panel.content;
  const model = panel.model!;
  const index = notebook.activeCellIndex + 1;
  let questions = 0;
  for (const cell of model.cells) {
    const data = CellModel.getNbgraderData(cell);
    if (data?.isGradable() && data.getType(cell.type) !== 'readonly') {
      questions++;
    }
  }
  const sources = Array.from(model.cells).map(cell => (cell.type === 'code' ? cell.sharedModel.getSource() : ''));
  const templates = questionTemplate(kind, questions + 1, language(panel), notebookChoiceLanguage(sources));
  // lay the new cells out in a copy of the notebook, so that every new id is
  // readable and different from the others
  const simulated = idCells(model.cells);
  simulated.splice(index, 0, ...templates.map(t => ({ cellType: t.cellType, source: t.source, gradeId: null as string | null })));
  const cells = templates.map((template: ITemplateCell, i) => {
    let metadata: any = {};
    if (template.nbgraderType) {
      const data = new ToolData();
      data.type = template.nbgraderType;
      data.id = suggestId(simulated, index + i, template.nbgraderType);
      simulated[index + i].gradeId = data.id;
      data.points = template.points ?? 0;
      metadata = { nbgrader: CellModel.newNbgraderData(data).toJson() };
    }
    return { cell_type: template.cellType, source: template.source, metadata };
  });
  model.sharedModel.insertCells(index, cells as any);
  notebook.activeCellIndex = index;
}

/**
 * Commands to write assignments: insert the solution and hidden-tests markers
 * and whole questions.
 */
export const createAssignmentCommands: JupyterFrontEndPlugin<void> = {
  id: COMMANDS_PLUGIN_ID,
  autoStart: true,
  requires: [INotebookTracker],
  optional: [ICommandPalette],
  activate: (app: JupyterFrontEnd, tracker: INotebookTracker, palette: ICommandPalette | null) => {
    const { commands, contextMenu } = app;
    // not in released (student) notebooks, which have checksums
    const isEnabled = () => {
      const panel = tracker.currentWidget;
      if (!panel || !panel.model) {
        return false;
      }
      for (const cell of panel.model.cells) {
        if ((cell.getMetadata('nbgrader') as any)?.checksum) {
          return false;
        }
      }
      return true;
    };
    const run = (f: (panel: NotebookPanel) => void) => () => {
      const panel = tracker.currentWidget;
      if (panel) {
        f(panel);
      }
    };

    commands.addCommand(commandIDs.wrapSolution, {
      label: 'Mark Solution Region',
      caption: 'Wrap the selected lines (or the whole cell) in BEGIN/END SOLUTION',
      isEnabled,
      execute: run(panel => wrapActiveCell(panel, false))
    });
    commands.addCommand(commandIDs.wrapHiddenTests, {
      label: 'Mark Hidden Tests',
      caption: 'Wrap the selected lines (or the whole cell) in BEGIN/END HIDDEN TESTS',
      isEnabled,
      execute: run(panel => wrapActiveCell(panel, true))
    });
    commands.addCommand(commandIDs.addAutogradedQuestion, {
      label: 'Add Autograded Question',
      caption: 'Insert a question text, an answer cell and a tests cell below the active cell',
      isEnabled,
      execute: run(panel => addQuestion(panel, 'autograded'))
    });
    commands.addCommand(commandIDs.addWrittenQuestion, {
      label: 'Add Written Question',
      caption: 'Insert a manually graded question (the question and the answer region in one cell) below the active cell',
      isEnabled,
      execute: run(panel => addQuestion(panel, 'written'))
    });
    commands.addCommand(commandIDs.addChoiceQuestion, {
      label: 'Add Multiple Choice Question',
      caption: 'Insert a question text, an answer cell with the options and a tests cell below the active cell',
      isEnabled,
      execute: run(panel => addQuestion(panel, 'choice'))
    });
    commands.addCommand(commandIDs.addTask, {
      label: 'Add Task',
      caption: 'Insert a manually graded task cell below the active cell',
      isEnabled,
      execute: run(panel => addQuestion(panel, 'task'))
    });

    for (const type of Object.keys(typeCommandIDs)) {
      const cellTypeAllowed = (cellType: string) => !(cellType !== 'code' && (type === 'solution' || type === 'tests' || type === 'question'));
      commands.addCommand(typeCommandIDs[type], {
        label: type === '' ? 'Set Cell Type: Not Graded' : `Set Cell Type: ${TYPE_LABELS[type]}`,
        caption: TYPE_HELP[type],
        isEnabled: () => {
          const model = tracker.currentWidget?.content.activeCell?.model;
          return isEnabled() && !!model && cellTypeAllowed(model.type);
        },
        execute: run(panel => {
          const model = panel.content.activeCell?.model;
          if (!model) {
            return;
          }
          if (type === '') {
            CellModel.setNbgraderData(null, model);
          } else {
            setType(panel, model, type as ToolData['type'], 1);
          }
        })
      });
    }

    for (const id of [...Object.values(commandIDs), ...Object.values(typeCommandIDs)]) {
      palette?.addItem({ command: id, category: CATEGORY });
    }
    const selector = '.jp-Notebook .jp-Cell';
    contextMenu.addItem({ type: 'separator', selector, rank: 100 });
    for (const id of [commandIDs.wrapSolution, commandIDs.wrapHiddenTests]) {
      contextMenu.addItem({ command: id, selector, rank: 101 });
    }
    console.debug('JupyterLab extension create-assignment-commands is activated!');
  }
};
