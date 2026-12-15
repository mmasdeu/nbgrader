import { parseChoice } from './choice';
import { splitQuestion } from './question';

/**
 * Checks of the nbgrader cells of a notebook that is being turned into an
 * assignment. They find, while the instructor is editing, the problems that
 * `nbgrader generate_assignment` would otherwise report later (or not at all).
 *
 * This module only works on plain data, so that it can be tested without
 * JupyterLab.
 */

/**
 * What the checks need to know about a cell.
 */
export interface ILintCell {
  cellType: 'code' | 'markdown' | 'raw';
  source: string;
  /** The nbgrader metadata of the cell, or null if it has none. */
  nbgrader: {
    grade_id?: string;
    grade?: boolean;
    solution?: boolean;
    task?: boolean;
    points?: number | string | null;
  } | null;
}

export type Severity = 'error' | 'warning';

export interface IIssue {
  /** Index of the cell in the notebook. */
  index: number;
  severity: Severity;
  message: string;
}

/**
 * The delimiters, as in the (configurable) defaults of the `ClearSolutions` and
 * `ClearHiddenTests` preprocessors. They are searched for anywhere in a line.
 */
export interface IMarkers {
  beginSolution: string;
  endSolution: string;
  beginHiddenTests: string;
  endHiddenTests: string;
}

export const DEFAULT_MARKERS: IMarkers = {
  beginSolution: 'BEGIN SOLUTION',
  endSolution: 'END SOLUTION',
  beginHiddenTests: 'BEGIN HIDDEN TESTS',
  endHiddenTests: 'END HIDDEN TESTS'
};

const VALID_ID = /^[a-zA-Z0-9_-]+$/;

/**
 * Check the delimited regions of a cell: `begin`/`end` must alternate, like the
 * preprocessors require. Returns the problems found.
 */
function checkRegions(
  source: string,
  begin: string,
  end: string,
  what: string
): { problems: string[]; hasRegion: boolean } {
  const problems: string[] = [];
  let inside = false;
  let hasRegion = false;
  for (const line of source.split('\n')) {
    if (line.includes(begin)) {
      if (inside) {
        problems.push(`Nested "${begin}" (the previous ${what} region was not closed).`);
      }
      inside = true;
      hasRegion = true;
    } else if (line.includes(end)) {
      if (!inside) {
        problems.push(`"${end}" without a matching "${begin}".`);
      }
      inside = false;
    }
  }
  if (inside) {
    problems.push(`Missing "${end}" for the "${begin}" of this cell.`);
  }
  return { problems, hasRegion };
}

/**
 * Check all the cells of a notebook.
 */
export function lintNotebook(cells: ILintCell[], markers: IMarkers = DEFAULT_MARKERS): IIssue[] {
  const issues: IIssue[] = [];
  const add = (index: number, severity: Severity, message: string) =>
    issues.push({ index, severity, message });

  // ids: format and uniqueness
  const byId = new Map<string, number[]>();
  cells.forEach((cell, index) => {
    const data = cell.nbgrader;
    if (!data) {
      return;
    }
    const id = data.grade_id;
    if (id === undefined || id === null || id === '') {
      // cells that are neither graded, solutions nor locked have no id
      if (data.grade || data.solution || data.task) {
        add(index, 'error', 'This cell has no nbgrader ID.');
      }
      return;
    }
    if (!VALID_ID.test(id)) {
      add(
        index,
        'error',
        `The ID "${id}" is invalid: IDs may only contain letters, numbers, hyphens and underscores.`
      );
    }
    byId.set(id, [...(byId.get(id) ?? []), index]);
  });
  byId.forEach((indices, id) => {
    if (indices.length > 1) {
      for (const index of indices) {
        const others = indices.filter(i => i !== index).map(i => i + 1);
        add(
          index,
          'error',
          `The ID "${id}" is also used by cell ${others.join(', ')}. IDs must be unique.`
        );
      }
    }
  });

  cells.forEach((cell, index) => {
    const data = cell.nbgrader;

    // delimited regions
    const solution = checkRegions(
      cell.source, markers.beginSolution, markers.endSolution, 'solution');
    for (const problem of solution.problems) {
      add(index, 'error', problem);
    }
    if (solution.hasRegion && !data?.solution) {
      add(
        index,
        'error',
        `This cell has a "${markers.beginSolution}" region but is not a solution cell ` +
          '(use "Manually graded answer" or "Autograded answer").'
      );
    }
    const hidden = checkRegions(
      cell.source, markers.beginHiddenTests, markers.endHiddenTests, 'hidden tests');
    for (const problem of hidden.problems) {
      add(index, 'error', problem);
    }
    if (hidden.hasRegion && !data?.grade) {
      add(
        index,
        'error',
        `This cell has a "${markers.beginHiddenTests}" region but is not a tests cell ` +
          '(use "Autograded tests").'
      );
    }

    // points
    if (data && (data.grade || data.task)) {
      const points = typeof data.points === 'string' ? parseFloat(data.points) : data.points;
      if (points === undefined || points === null || Number.isNaN(points)) {
        add(index, 'error', 'The number of points is missing.');
      } else if (points < 0) {
        add(index, 'error', 'The number of points cannot be negative.');
      } else if (points === 0) {
        add(index, 'warning', 'This cell is worth 0 points.');
      }
    }
  });

  // a question in a single cell is split into its answer and its tests for the students
  cells.forEach((cell, index) => {
    const data = cell.nbgrader;
    if (cell.cellType !== 'code' || !data?.solution || !data.grade) {
      return;
    }
    const parts = splitQuestion(cell.source);
    if (parts === null) {
      return;
    }
    if (parts.tests.trim() === '') {
      add(index, 'error', 'There are no tests after the "AUTOGRADER TESTS" line of this question.');
    }
    if (!parts.answer.includes(markers.beginSolution)) {
      add(
        index,
        'error',
        `The answer of this question has no "${markers.beginSolution}" region: students would get the cell as it is.`
      );
    }
    // the tests of the question get the ID of the cell followed by "-tests"
    const testsId = `${data.grade_id}-tests`;
    const clash = cells.findIndex((c, i) => i !== index && c.nbgrader?.grade_id === testsId);
    if (clash >= 0) {
      add(
        index,
        'error',
        `The tests of this question get the ID "${testsId}", which cell ${clash + 1} already uses.`
      );
    }
    // a multiple choice question also gets a cell with its question, for the students
    const choice = parseChoice(cell.source);
    if (choice !== null && choice.question.trim() !== '') {
      const questionId = `${data.grade_id}-question`;
      const other = cells.findIndex((c, i) => i !== index && c.nbgrader?.grade_id === questionId);
      if (other >= 0) {
        add(
          index,
          'error',
          `The question of this multiple choice question is a cell with the ID "${questionId}", which cell ${other + 1} already uses.`
        );
      }
    }
  });

  // an autograded answer is graded by a tests cell somewhere after it
  cells.forEach((cell, index) => {
    const data = cell.nbgrader;
    if (data?.solution && !data.grade && cell.cellType === 'code') {
      const hasTests = cells
        .slice(index + 1)
        .some(c => c.nbgrader?.grade && !c.nbgrader.solution && c.cellType === 'code');
      if (!hasTests) {
        add(index, 'warning', 'This autograded answer has no "Autograded tests" cell after it.');
      }
    }
  });

  return issues.sort((a, b) => a.index - b.index);
}
