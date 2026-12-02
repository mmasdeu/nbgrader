import { test as jupyterLabTest, galata, IJupyterLabPageFixture, expect } from "@jupyterlab/galata";
import * as path from "path";
import * as fs from 'fs';

import { test as notebookTest } from './utils/notebook_fixtures';
import { waitForErrorModal, closeErrorModal } from "./utils/test_utils";
import { NotebookPanel } from "@jupyterlab/notebook";

const testDir = process.env.NBGRADER_TEST_DIR || '';
if (!testDir){
  throw new Error('Test directory not provided');
}
if (!fs.existsSync(testDir)){
  throw new Error(`Test directory ${testDir} doesn't exists`);
}

const tempPath = 'nbgrader-create-assignments-test';

let test = jupyterLabTest;

const baseTestUse = {
  tmpPath: tempPath,
  mockSettings: {
    '@jupyterlab/apputils-extension:notification': {
      fetchNews: 'false'
    }
  }
}

const isNotebook = process.env.NBGRADER_TEST_IS_NOTEBOOK;
if (isNotebook) {
  test = notebookTest;
  test.use({
    ...baseTestUse,
    autoGoto: false
  });
}
else {
  test.use(baseTestUse);
}

const nbFiles = ["blank.ipynb", "task.ipynb", "old-schema.ipynb"];

/*
 * Copy notebook files before each test.
 */
test.beforeEach(async ({ request, tmpPath }) => {
  if (request === undefined) throw new Error("Request is undefined.");

  const contents = galata.newContentsHelper(request);

  if (await contents.fileExists("nbgrader_config.py")) {
    await contents.deleteFile("nbgrader_config.py");
  }
  await contents.uploadFile(
    path.resolve(__dirname, "./files/nbgrader_config.py"),
    "nbgrader_config.py"
  );

  await contents.createDirectory(tmpPath);

  nbFiles.forEach((elem) => {
    contents.uploadFile(
      path.resolve(__dirname, `./files/${elem}`),
      `${tmpPath}/${elem}`
    );
  });
});

/*
 * Delete temp directory at the end of test.
 */
test.afterEach(async ({ request, page, tmpPath }) => {
  if (request === undefined) throw new Error("Request is undefined.");

  if (!isNotebook) {
    // Close opened notebook.
    while (await page.notebook.isAnyActive()) {
      await page.notebook.close();
    }
  }
  await page.kernel.shutdownAll();

  const contents = galata.newContentsHelper(request, page);
  await contents.deleteDirectory(tmpPath);
});

/**
 * Save the current active notebook.
 * TODO: use only the page.notebook helper when it work with notebook.
 */
const saveNotebook = async (page: IJupyterLabPageFixture): Promise<void> => {
  if (isNotebook) {
    await page.evaluate(async () => {
      await window.galata.saveActiveNotebook();
    });
  } else {
    await page.notebook.save();
  }
}
/*
 * Get the nbgrader's metadata of a cell.
 */
const getCellMetadata = async (
  page: IJupyterLabPageFixture,
  cell_number: number = 0
) => {
  return await page.evaluate((cell_num) => {
    var nb = window.jupyterapp.shell.currentWidget as NotebookPanel;
    return nb.model?.cells.get(cell_num)?.getMetadata("nbgrader");
  }, cell_number);
};

/*
 * Open a notebook and turn on the "Create assignment" mode: a button on every cell.
 */
const openAndActivate = async (page: IJupyterLabPageFixture, tmpPath: string, name = "blank.ipynb") => {
  if (isNotebook) {
    await page.goto(`notebooks/${tmpPath}/${name}`);
  } else {
    await page.notebook.open(name);
    await page.notebook.activate(name);
  }
  await page.locator(".nbgrader-AuthoringToggle").click();
  await expect(page.locator(".nbgrader-AuthoringToggle")).toHaveAttribute("aria-pressed", "true");
};

/*
 * Open the popup of the nbgrader settings of a cell (by clicking its button).
 */
const openPopup = async (page: IJupyterLabPageFixture, index = 0) => {
  await page.locator(".jp-Notebook .jp-Cell").nth(index).locator(".nbgrader-CellBadge").click();
  await expect(page.locator(".nbgrader-BadgePopup")).toBeVisible();
};

/*
 * Choose the type of the cell in its popup (the popup stays open).
 */
const selectType = async (page: IJupyterLabPageFixture, type: string) => {
  await page.locator(".nbgrader-BadgePopup select").selectOption(type);
};

const setPopupField = async (page: IJupyterLabPageFixture, field: "id" | "points", value: string) => {
  await page.locator(`.nbgrader-BadgePopup input.nbgrader-BadgePopup-${field}`).fill(value);
  await page.keyboard.press("Enter");
};

const summary = (page: IJupyterLabPageFixture) => page.locator(".nbgrader-Summary");

/*
 * Without the mode, a notebook is left alone (no badge, no summary).
 */
test("no buttons without the mode", async ({ page, tmpPath }) => {
  if (isNotebook) {
    await page.goto(`notebooks/${tmpPath}/blank.ipynb`);
  } else {
    await page.notebook.open("blank.ipynb");
    await page.notebook.activate("blank.ipynb");
  }
  await expect(page.locator(".nbgrader-AuthoringToggle")).toBeVisible();
  await expect(page.locator(".nbgrader-CellBadge")).toHaveCount(0);
  await expect(summary(page)).toBeHidden();
});

/*
 * Make a cell a manually graded cell, set its points and ID, and remove it again.
 */
test("manual cell", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  expect(await getCellMetadata(page)).toBeUndefined();

  await openPopup(page);
  await selectType(page, "manual");
  let metadata = await getCellMetadata(page);
  expect(metadata).toHaveProperty("solution", true);
  expect(metadata).toHaveProperty("grade", true);
  expect(metadata).toHaveProperty("locked", false);
  expect(metadata).toHaveProperty("points", 1);
  expect(metadata["grade_id"]).toBeTruthy();

  await setPopupField(page, "points", "2");
  expect(await getCellMetadata(page)).toHaveProperty("points", 2);
  await setPopupField(page, "id", "foo");
  expect(await getCellMetadata(page)).toHaveProperty("grade_id", "foo");
  await expect(summary(page)).toContainText("2 pts");

  await saveNotebook(page);

  await selectType(page, "");
  expect(await getCellMetadata(page)).toBeUndefined();
});

/*
 * Manually graded: the students answer in the cell (an answer), or in cells of their own (a task).
 * Tasks are markdown cells.
 */
test("task cell", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await page.locator(".jp-Cell .jp-InputArea-prompt").nth(0).click();
  await page.keyboard.press("m");
  await openPopup(page);
  await selectType(page, "manual");
  expect(await getCellMetadata(page)).toHaveProperty("solution", true);
  await page.locator(".nbgrader-BadgePopup select.nbgrader-BadgePopup-mode").selectOption("own");
  const metadata = await getCellMetadata(page);
  expect(metadata).toHaveProperty("task", true);
  expect(metadata).toHaveProperty("locked", true);
  await setPopupField(page, "points", "3");
  expect(await getCellMetadata(page)).toHaveProperty("points", 3);
  await expect(summary(page)).toContainText("3 pts");
  // back to an answer
  await page.locator(".nbgrader-BadgePopup select.nbgrader-BadgePopup-mode").selectOption("here");
  expect(await getCellMetadata(page)).toHaveProperty("solution", true);
});

/*
 * A code cell has no choice of where the students answer.
 */
test("no task choice for code cells", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await openPopup(page);
  await selectType(page, "manual");
  await expect(page.locator(".nbgrader-BadgePopup select.nbgrader-BadgePopup-mode")).toBeHidden();
});

/*
 * A multiple choice question: an answer cell with the options, and a tests cell after it.
 */
test("multiple choice question", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await openPopup(page);
  await selectType(page, "choice");
  await expect(page.locator(".jp-Notebook .jp-Cell")).toHaveCount(2);
  await page.locator(".nbgrader-BadgePopup textarea").fill("Paris\nRome\nMadrid");
  await page.locator(".nbgrader-BadgePopup select.nbgrader-BadgePopup-correct").focus();
  await page.locator(".nbgrader-BadgePopup select.nbgrader-BadgePopup-correct").selectOption("1");
  await setPopupField(page, "points", "4");

  const answer = await getCellMetadata(page, 0);
  expect(answer).toHaveProperty("solution", true);
  expect(answer).toHaveProperty("grade", false);
  const tests = await getCellMetadata(page, 1);
  expect(tests).toHaveProperty("grade", true);
  expect(tests).toHaveProperty("locked", true);
  expect(tests).toHaveProperty("points", 4);
  await expect(page.locator(".jp-Notebook .jp-Cell").nth(0).locator(".nbgrader-CellBadge")).toContainText(
    "Multiple choice question"
  );
  await expect(summary(page)).toContainText("4 pts");
});

/*
 * An autograded question: the answer and its tests in one cell (the types "Autograded answer" and
 * "Autograded tests" for separate cells are still offered).
 */
test("autograded question", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await openPopup(page);
  await expect(page.locator(".nbgrader-BadgePopup option[value='solution']")).toHaveCount(1);
  await expect(page.locator(".nbgrader-BadgePopup option[value='tests']")).toHaveCount(1);
  await expect(page.locator(".nbgrader-BadgePopup option[value='manual']")).toHaveText("Manually graded answer");
  await selectType(page, "question");
  const metadata = await getCellMetadata(page);
  expect(metadata).toHaveProperty("solution", true);
  expect(metadata).toHaveProperty("grade", true);
  expect(metadata).toHaveProperty("locked", false);
  expect(metadata).toHaveProperty("points", 1);
  await expect(page.locator(".jp-Notebook .jp-Cell").nth(0).locator(".nbgrader-CellBadge")).toContainText(
    "Autograded question"
  );
  await expect(page.locator(".nbgrader-BadgePopup input.nbgrader-BadgePopup-points")).toBeVisible();
  await expect(page.locator(".jp-Notebook .jp-Cell").nth(0)).toContainText("AUTOGRADER TESTS");
});

/*
 * Negative points are refused and the previous points are kept.
 */
test("negative points", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await openPopup(page);
  await selectType(page, "manual");
  await setPopupField(page, "points", "2");
  await setPopupField(page, "points", "-1");
  expect(await getCellMetadata(page)).toHaveProperty("points", 2);
});

/*
 * Two cells with the same ID are reported in the toolbar and listed there.
 */
test("duplicate ids are reported", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await openPopup(page);
  await selectType(page, "manual");
  await setPopupField(page, "id", "same");
  await page.keyboard.press("Escape");

  // a second cell, with the same id
  await page.locator(".jp-Cell .jp-InputArea-prompt").nth(0).click();
  await page.keyboard.press("b");
  await openPopup(page, 1);
  await selectType(page, "manual");
  await setPopupField(page, "id", "same");
  await page.keyboard.press("Escape");

  await expect(summary(page)).toContainText("error");
  await summary(page).click();
  await expect(page.locator(".nbgrader-BadgePopup-issues li").first()).toBeVisible();
});

/*
 * A notebook with an old version of the metadata offers to update it when it is opened.
 */
test("schema version", async ({ page, tmpPath }) => {
  if (isNotebook) {
    await page.goto(`notebooks/${tmpPath}/old-schema.ipynb`);
  } else {
    await page.notebook.open("old-schema.ipynb");
    await page.notebook.activate("old-schema.ipynb");
  }
  await waitForErrorModal(page);
  await closeErrorModal(page);
});

/*
 * Code-only types cannot be chosen for a markdown cell.
 */
test("markdown cells cannot be questions", async ({ page, tmpPath }) => {
  await openAndActivate(page, tmpPath);
  await page.locator(".jp-Cell .jp-InputArea-prompt").nth(0).click();
  await page.keyboard.press("m");
  await openPopup(page);
  await expect(page.locator(".nbgrader-BadgePopup select option[value='question']")).toBeDisabled();
  await expect(page.locator(".nbgrader-BadgePopup select option[value='choice']")).toBeDisabled();
  await expect(page.locator(".nbgrader-BadgePopup select option[value='manual']")).toBeEnabled();
});
