import { choiceCellSource, texts as choiceTexts } from './choice';
import { joinQuestion } from './question';
import { DEFAULT_MARKERS } from './lint';

/**
 * Pure helpers for the commands that insert nbgrader markers and question
 * templates while creating an assignment.
 */

const SLASH_LANGUAGES = [
  'javascript', 'typescript', 'java', 'scala', 'kotlin', 'c', 'c++', 'c#',
  'go', 'rust', 'swift', 'php', 'groovy', 'node', 'sas'
];
const PERCENT_LANGUAGES = ['matlab', 'octave'];

/**
 * The comment marker that precedes the delimiters in a language (`###` for
 * Python, as in the nbgrader documentation). Defaults to `#`.
 */
export function commentPrefix(language: string | null | undefined): string {
  const lang = (language ?? '').toLowerCase();
  if (SLASH_LANGUAGES.includes(lang)) {
    return '//';
  }
  if (PERCENT_LANGUAGES.includes(lang)) {
    return '%';
  }
  return '###';
}

/**
 * Wrap lines of a cell's source in a pair of delimiters, indented like the
 * first wrapped line.
 *
 * @param source The source of the cell.
 * @param first The first line to wrap (0-based), or null to wrap the whole cell.
 * @param last The last line to wrap (inclusive).
 */
export function wrapRegion(
  source: string,
  first: number | null,
  last: number | null,
  begin: string,
  end: string,
  prefix: string
): string {
  const lines = source.split('\n');
  const from = first === null ? 0 : Math.max(0, Math.min(first, lines.length - 1));
  const to = last === null ? lines.length - 1 : Math.max(from, Math.min(last, lines.length - 1));
  const indent = /^\s*/.exec(lines[from])![0];
  return [
    ...lines.slice(0, from),
    `${indent}${prefix} ${begin}`,
    ...lines.slice(from, to + 1),
    `${indent}${prefix} ${end}`,
    ...lines.slice(to + 1)
  ].join('\n');
}

/**
 * Wrap lines of the source of a Markdown cell in a pair of delimiters written as HTML
 * comments, which are not shown when the cell is rendered (nbgrader only looks for
 * the words of the delimiters in a line).
 */
export function wrapMarkdownRegion(
  source: string,
  first: number | null,
  last: number | null,
  begin: string,
  end: string
): string {
  return wrapRegion(source, first, last, begin, end, '<!--').replace(
    new RegExp(`^(\\s*)<!-- (${begin}|${end})$`, 'gm'),
    '$1<!-- $2 -->'
  );
}

export const wrapSolution = (
  source: string,
  first: number | null,
  last: number | null,
  language?: string | null,
  markdown = false
) =>
  markdown
    ? wrapMarkdownRegion(source, first, last, DEFAULT_MARKERS.beginSolution, DEFAULT_MARKERS.endSolution)
    : wrapRegion(source, first, last, DEFAULT_MARKERS.beginSolution, DEFAULT_MARKERS.endSolution, commentPrefix(language));

export const wrapHiddenTests = (source: string, first: number | null, last: number | null, language?: string | null) =>
  wrapRegion(
    source, first, last, DEFAULT_MARKERS.beginHiddenTests, DEFAULT_MARKERS.endHiddenTests, commentPrefix(language));

export type QuestionKind = 'autograded' | 'written' | 'task' | 'choice';

/**
 * A cell of a question template.
 */
export interface ITemplateCell {
  cellType: 'code' | 'markdown';
  source: string;
  /** The nbgrader cell type (as in the Create Assignment tool); a plain cell if missing. */
  nbgraderType?: 'solution' | 'tests' | 'manual' | 'task' | 'question';
  points?: number;
}

/**
 * The cells to insert for a new question.
 *
 * @param number The number of the question, shown in its title.
 */
export function questionTemplate(
  kind: QuestionKind,
  number: number,
  language?: string | null,
  choiceLanguage?: string
): ITemplateCell[] {
  const prefix = commentPrefix(language);
  const prompt: ITemplateCell = {
    cellType: 'markdown',
    source: `### Question ${number}\n\nDescribe the question here.`
  };
  switch (kind) {
    case 'autograded':
      // the answer and its tests in one cell: nbgrader splits it in two for the students
      return [
        prompt,
        {
          cellType: 'code',
          source: joinQuestion(
            wrapSolution(`${prefix} write the solution here`, null, null, language),
            `${prefix} replace with the tests of question ${number}\nassert True`,
            language
          ),
          nbgraderType: 'question',
          points: 1
        }
      ];
    case 'written':
      // one cell: the question, and the solution region that students get as "YOUR ANSWER HERE"
      return [
        {
          cellType: 'markdown',
          source: wrapSolution(
            `${prompt.source}\n\nThe answer of the instructor (students get "YOUR ANSWER HERE" instead).`,
            prompt.source.split('\n').length + 1,
            prompt.source.split('\n').length + 1,
            language,
            true
          ),
          nbgraderType: 'manual',
          points: 1
        }
      ];
    case 'task':
      return [{ ...prompt, nbgraderType: 'task', points: 1 }];
    case 'choice':
      // the whole question is one cell
      return [
        {
          cellType: 'code',
          // in the language of the other questions of the notebook
          source: choiceCellSource(
            choiceTexts(choiceLanguage).options,
            0,
            `### ${choiceTexts(choiceLanguage).title} ${number}\n\n${choiceTexts(choiceLanguage).describe}`,
            undefined,
            choiceLanguage
          ),
          nbgraderType: 'question',
          points: 1
        }
      ];
  }
}
