/**
 * Multiple choice questions.
 *
 * nbgrader has no multiple choice cells, so a question is a cell of the kind
 * that holds an answer and its tests (see question.ts), written for you by the
 * popup. It also holds the question (as Markdown in comments) and the options,
 * and the student sets `answer` to the letter of the chosen option. Nothing is
 * stored in the metadata: the cell is recognised, and the question read back,
 * from its text. That also keeps the correct answer out of the notebook the
 * students get, since it is only in the solution region and the hidden tests.
 *
 *     # Multiple choice question: ...   (or the same in Catalan or Spanish)
 *     # The question, in **Markdown**.
 *     #   A) first option
 *     #   B) second option
 *     answer = None
 *     ### BEGIN SOLUTION
 *     answer = "B"
 *     ### END SOLUTION
 *
 *     ### AUTOGRADER TESTS
 *     assert answer in ("A", "B"), "Set answer to one of: A, B"
 *     ### BEGIN HIDDEN TESTS
 *     if answer != "B":
 *         display({"application/vnd.nbgrader.score+json": {"fraction": -1.0}}, raw=True)
 *     ### END HIDDEN TESTS
 *
 * The students get the first part as their answer cell and the second as the
 * tests cell. A wrong answer gets a negative score, a fraction of the points of
 * the question (by default 1 / (number of options - 1), so that guessing is
 * worth nothing on average); an answer that is not given, or is not an option,
 * gets 0. Without penalty the hidden test is `assert answer == "B"`.
 */

import { joinQuestion, splitQuestion } from './question';

/**
 * The kernel languages in which a question can be written: the cells are Python
 * (`answer = None`, `display(...)`), and SageMath is Python too. A notebook
 * without a kernel language is taken to be Python.
 */
export function choiceSupported(language: string | null | undefined): boolean {
  return !language || /^(python|sage)/i.test(language);
}

/** The letters of the options. */
export const LETTERS = 'ABCDEFGHIJ';
export const MAX_OPTIONS = LETTERS.length;
export const MIN_OPTIONS = 2;

export const DEFAULT_OPTIONS = ['First option', 'Second option', 'Third option'];

/**
 * The languages of the text that a question shows in its cell (the first line,
 * and the message of the check): a question keeps the language it was written
 * in, and a new question takes the language of the others in the notebook.
 */
export interface IChoiceTexts {
  /** The first line of the cell. */
  header: string;
  /** The message of the check that the answer is one of the options. */
  oneOf: string;
  /** The placeholders of a new question: its title (followed by its number), text and options. */
  title: string;
  describe: string;
  options: string[];
}

export const CHOICE_LANGUAGES: { [language: string]: IChoiceTexts } = {
  en: {
    header: '# Multiple choice question: set `answer` to the letter of your choice, e.g. answer = "A".',
    oneOf: 'Set answer to one of',
    title: 'Question',
    describe: 'Describe the question here.',
    options: ['First option', 'Second option', 'Third option']
  },
  ca: {
    header: '# Pregunta de resposta múltiple: assigneu a `answer` la lletra de la resposta triada, p. ex. answer = "A".',
    oneOf: 'Assigneu a answer una de les lletres',
    title: 'Pregunta',
    describe: "Escriviu aquí l'enunciat.",
    options: ['Primera opció', 'Segona opció', 'Tercera opció']
  },
  es: {
    header: '# Pregunta de respuesta múltiple: asigne a `answer` la letra de la respuesta elegida, p. ej. answer = "A".',
    oneOf: 'Asigne a answer una de las letras',
    title: 'Pregunta',
    describe: 'Escriba aquí el enunciado.',
    options: ['Primera opción', 'Segunda opción', 'Tercera opción']
  }
};

export const DEFAULT_CHOICE_LANGUAGE = 'en';

export function texts(language: string | undefined): IChoiceTexts {
  return CHOICE_LANGUAGES[language ?? DEFAULT_CHOICE_LANGUAGE] ?? CHOICE_LANGUAGES[DEFAULT_CHOICE_LANGUAGE];
}

/** The language of a first line, or null if it is not the first line of a question. */
function headerLanguage(line: string): string | null {
  const found = Object.keys(CHOICE_LANGUAGES).find(language => CHOICE_LANGUAGES[language].header === line);
  return found ?? null;
}

const OPTION_LINE = /^#   ([A-J])\) ?(.*)$/;

/** The question and its options, as the student sees them. */
export interface IChoiceQuestion {
  /** The text of the question, in Markdown (may be empty). */
  question: string;
  options: string[];
  /** The language of the first line (a key of CHOICE_LANGUAGES). */
  language: string;
}

/** The question as the instructor writes it. */
export interface IChoice extends IChoiceQuestion {
  /** The index of the correct option. */
  correct: number;
}

/** The checks of the tests cell. */
export interface IChoiceTests {
  /** The number of options. */
  count: number;
  /** The index of the correct option. */
  correct: number;
  /** The fraction of the points that a wrong answer costs (0: nothing). */
  penalty: number;
}

/**
 * By default a wrong answer costs 1 / (n - 1) of the points of the question,
 * so that the expected score of a random guess among the n options is 0.
 */
export function defaultPenalty(count: number): number {
  return count > 1 ? 1 / (count - 1) : 0;
}

/** Clean the text of the options: one line each, no empty ones, at most MAX_OPTIONS. */
export function cleanOptions(text: string | string[]): string[] {
  const lines = Array.isArray(text) ? text : text.split('\n');
  return lines
    .map(line => line.replace(/\s+/g, ' ').trim())
    .filter(line => line !== '')
    .slice(0, MAX_OPTIONS);
}

function questionLines(question: string): string[] {
  const text = question.replace(/\s+$/, '').replace(/^\n+/, '');
  return text === '' ? [] : text.split('\n').map(line => (line === '' ? '#' : `# ${line}`));
}

function head(options: string[], question: string, language?: string): string[] {
  const lines = [texts(language).header, ...questionLines(question)];
  options.forEach((option, i) => lines.push(`#   ${LETTERS[i]}) ${option}`));
  return lines;
}

/** The source of the answer cell (what the students get). */
export function choiceAnswerSource(options: string[], correct: number, question = '', language?: string): string {
  return [
    ...head(options, question, language),
    'answer = None',
    '### BEGIN SOLUTION',
    `answer = "${LETTERS[correct]}"`,
    '### END SOLUTION'
  ].join('\n');
}

/** The source of the answer cell once a student has chosen an option. */
export function studentSource(options: string[], chosen: number, question = '', language?: string): string {
  return [...head(options, question, language), `answer = "${LETTERS[chosen]}"`].join('\n');
}

/** The source of the tests cell that checks the answer cell. */
export function choiceTestSource(
  count: number,
  correct: number,
  penalty = defaultPenalty(count),
  language?: string
): string {
  const letters = Array.from({ length: count }, (_, i) => LETTERS[i]);
  const quoted = letters.map(letter => `"${letter}"`).join(', ');
  const message = `${texts(language).oneOf}: ${letters.join(', ')}`;
  const lines = [`assert answer in (${quoted}), "${message}"`, '### BEGIN HIDDEN TESTS'];
  if (penalty > 0) {
    lines.push(
      '# a wrong answer costs a fraction of the points of the question; no answer costs nothing',
      `if answer != "${LETTERS[correct]}":`,
      `    display({"application/vnd.nbgrader.score+json": {"fraction": ${-penalty}}}, raw=True)`
    );
  } else {
    lines.push(`assert answer == "${LETTERS[correct]}"`);
  }
  lines.push('### END HIDDEN TESTS');
  return lines.join('\n');
}

/**
 * Read the question and the options from the source of an answer cell. This
 * works on the instructor's cell and on the student's (where the solution
 * region has been replaced), or returns null for any other cell.
 */
export function parseQuestion(source: string): IChoiceQuestion | null {
  const lines = source.split('\n');
  const language = headerLanguage(lines[0]);
  if (language === null) {
    return null;
  }
  // the comments after the header end at the line `answer = ...`
  let end = 1;
  while (end < lines.length && lines[end].startsWith('#')) {
    end++;
  }
  const comments = lines.slice(1, end);
  // the options are the last lines of the comments: A), B), ... in order, up to
  // the end (a line of the question that looks like an option is not one)
  for (let start = comments.length - 1; start >= 0; start--) {
    const first = OPTION_LINE.exec(comments[start]);
    if (!first || first[1] !== 'A') {
      continue;
    }
    const options: string[] = [];
    let valid = true;
    for (const line of comments.slice(start)) {
      const match = OPTION_LINE.exec(line);
      if (!match || match[1] !== LETTERS[options.length]) {
        valid = false;
        break;
      }
      options.push(match[2]);
    }
    if (valid && options.length >= MIN_OPTIONS) {
      const question = comments
        .slice(0, start)
        .map(line => (line.startsWith('# ') ? line.slice(2) : line.slice(1)))
        .join('\n')
        .replace(/\s+$/, '');
      return { question, options, language };
    }
  }
  return null;
}

/** The options of a question (see `parseQuestion`). */
export function parseOptions(source: string): string[] | null {
  return parseQuestion(source)?.options ?? null;
}

/**
 * The index of the option a student has chosen (the line `answer = "B"` outside
 * a solution region), or null if the answer has not been given.
 */
export function readAnswer(source: string): number | null {
  const options = parseOptions(source);
  if (options === null) {
    return null;
  }
  for (const line of source.split('\n')) {
    if (line.trim() === '### BEGIN SOLUTION') {
      return null;
    }
    const match = /^answer = "([A-J])"\s*$/.exec(line);
    if (match && LETTERS.indexOf(match[1]) < options.length) {
      return LETTERS.indexOf(match[1]);
    }
  }
  return null;
}

/**
 * Read a question back from the source of its answer cell, or null if the cell
 * is not the instructor's answer cell of a multiple choice question.
 */
export function parseChoice(source: string): IChoice | null {
  const parsed = parseQuestion(source);
  const correct = /### BEGIN SOLUTION\s*\n\s*answer = "([A-J])"\s*\n\s*### END SOLUTION/.exec(source);
  if (parsed === null || !correct) {
    return null;
  }
  const index = LETTERS.indexOf(correct[1]);
  return index < parsed.options.length ? { ...parsed, correct: index } : null;
}

/**
 * Read the checks of the tests of a question, from the source of its cell (or of
 * the tests alone), or null if the cell is not one.
 */
export function parseTests(source: string): IChoiceTests | null {
  const tests = splitQuestion(source)?.tests ?? source;
  const count = /^assert answer in \(((?:"[A-J]"(?:, )?)+)\)/m.exec(tests);
  if (!count) {
    return null;
  }
  const hidden = tests.split('### BEGIN HIDDEN TESTS')[1];
  if (hidden === undefined) {
    return null;
  }
  const n = count[1].split(',').length;
  const wrong = /^if answer != "([A-J])":\s*\n\s*display\(\{"application\/vnd\.nbgrader\.score\+json": \{"fraction": (-[0-9.e+-]+)\}\}, raw=True\)/m.exec(hidden);
  if (wrong) {
    return { count: n, correct: LETTERS.indexOf(wrong[1]), penalty: -parseFloat(wrong[2]) };
  }
  const right = /^assert answer == "([A-J])"/m.exec(hidden);
  return right ? { count: n, correct: LETTERS.indexOf(right[1]), penalty: 0 } : null;
}

/**
 * The source of the cell of a question, for the instructor: the answer cell
 * and the tests.
 */
export function choiceCellSource(
  options: string[],
  correct: number,
  question = '',
  penalty = defaultPenalty(options.length),
  language?: string
): string {
  return joinQuestion(
    choiceAnswerSource(options, correct, question, language),
    choiceTestSource(options.length, correct, penalty, language)
  );
}

/**
 * The language of the questions already in a notebook (of the first one), or
 * the default: the language a new question is written in.
 */
export function notebookChoiceLanguage(sources: Iterable<string>): string {
  for (const source of sources) {
    const language = headerLanguage(source.split('\n')[0]);
    if (language !== null) {
      return language;
    }
  }
  return DEFAULT_CHOICE_LANGUAGE;
}
