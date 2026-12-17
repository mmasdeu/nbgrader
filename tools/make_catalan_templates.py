#!/usr/bin/env python
"""Write the Catalan notebook templates of the "+ notebook" button (nbgrader/starter_notebooks/ca_*.ipynb).

The notebooks are written from this script so that they stay consistent with the formats of nbgrader (the one-cell
questions, the multiple choice questions of ``nbgrader.choice``). Run it again after changing it:

    python tools/make_catalan_templates.py

The code of the templates works with a Python 3 kernel and with SageMath (``**`` and not ``^``, no divisions whose
result depends on the kernel); the formgrader gives the new notebook the kernel chosen in its dialog.
"""
import os
import sys

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from nbgrader.choice import choice_cell_source  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "nbgrader", "starter_notebooks")


def nbgrader(grade_id, grade=False, solution=False, locked=False, task=False, points=None):
    meta = {"schema_version": 3, "grade_id": grade_id, "grade": grade, "solution": solution,
            "locked": locked or (grade and not solution) or task}
    if task:
        meta["task"] = True
    if points is not None:
        meta["points"] = points
    return {"nbgrader": meta}


class Builder:
    """The cells of a notebook, with stable cell ids (the grade id, or the name of the notebook and a number)."""

    def __init__(self, name):
        self.name = name
        self.cells = []

    def _add(self, cell, grade_id=None):
        cell["id"] = grade_id or "{}-{}".format(self.name, len(self.cells) + 1)
        self.cells.append(cell)

    def text(self, source):
        """An ordinary Markdown cell."""
        self._add(new_markdown_cell(source))

    def code(self, source=""):
        """An ordinary code cell."""
        self._add(new_code_cell(source))

    def readonly(self, grade_id, source, markdown=False):
        cell = new_markdown_cell(source) if markdown else new_code_cell(source)
        cell.metadata.update(nbgrader(grade_id, locked=True))
        self._add(cell, grade_id)

    def question(self, grade_id, points, source):
        """An autograded question: the answer and its tests in one cell."""
        self._add(new_code_cell(source, metadata=nbgrader(grade_id, grade=True, solution=True, points=points)),
                  grade_id)

    def answer(self, grade_id, source):
        """An autograded answer (the tests are in cells of their own)."""
        self._add(new_code_cell(source, metadata=nbgrader(grade_id, solution=True)), grade_id)

    def tests(self, grade_id, points, source):
        self._add(new_code_cell(source, metadata=nbgrader(grade_id, grade=True, locked=True, points=points)),
                  grade_id)

    def choice(self, grade_id, points, question, options, correct, penalty=None):
        self.question(grade_id, points, choice_cell_source(question, options, correct, penalty, language="ca"))

    def written(self, grade_id, points, question, solution):
        """A manually graded answer in Markdown: the question and the answer in one cell."""
        source = "{}\n\n<!-- BEGIN SOLUTION -->\n{}\n<!-- END SOLUTION -->".format(question, solution)
        self._add(new_markdown_cell(source, metadata=nbgrader(grade_id, grade=True, solution=True, points=points)),
                  grade_id)

    def manual_code(self, grade_id, points, source):
        """A manually graded answer in a code cell."""
        self._add(new_code_cell(source, metadata=nbgrader(grade_id, grade=True, solution=True, points=points)),
                  grade_id)

    def task(self, grade_id, points, source):
        self._add(new_markdown_cell(source, metadata=nbgrader(grade_id, task=True, points=points)), grade_id)

    def write(self):
        nb = new_notebook(cells=self.cells)
        nb.metadata["kernelspec"] = {"name": "python3", "language": "python", "display_name": "Python 3"}
        nb.metadata["language_info"] = {"name": "python"}
        nbformat.validate(nb)
        path = os.path.join(OUT, self.name + ".ipynb")
        with open(path, "w", encoding="utf-8") as f:
            nbformat.write(nb, f)
        print("wrote", os.path.relpath(path))


def blank():
    b = Builder("ca_buida")
    b.text("# Títol de la tasca\n\nEscriviu aquí les instruccions per als estudiants.")
    b.write()


def every_type():
    b = Builder("ca_tipus")
    b.text(
        "# Títol de la tasca\n\n"
        "Aquesta plantilla té un exemple de cada tipus de cel·la de nbgrader. Premeu **Create assignment** a la barra "
        "d'eines: cada cel·la mostra el seu tipus en una etiqueta (feu-hi clic per canviar-lo, i també l'identificador i "
        "els punts), i els punts es veuen al marge esquerre. Esborreu les preguntes que no us calguin, i canvieu aquest "
        "text per les instruccions per als estudiants. El botó **Student view** mostra la tasca tal com la veuran ells.\n\n"
        "| Pregunta | Tipus |\n"
        "|---|---|\n"
        "| Preliminars | cel·la de només lectura (*Read-only*) |\n"
        "| 1 | pregunta autoavaluada: la resposta i les proves en una sola cel·la (*Autograded question*) |\n"
        "| 2 | pregunta autoavaluada amb puntuació parcial |\n"
        "| 3 | resposta i proves en cel·les separades (*Autograded answer* i *Autograded tests*) |\n"
        "| 4 | pregunta de resposta múltiple (*Multiple choice question*) |\n"
        "| 5 | resposta escrita, corregida a mà (*Manually graded answer*) |\n"
        "| 6 | codi corregit a mà (*Manually graded answer*, en una cel·la de codi) |\n"
        "| 7 | tasca, corregida a mà (*Manually graded answer*, amb les respostes en cel·les pròpies) |")

    b.text(
        "## Preliminars\n\n"
        "La funció `es_primer` de la cel·la següent us pot ser útil. És una cel·la **de només lectura**: podeu executar-la, "
        "però si la modifiqueu els canvis no es tindran en compte.")
    b.readonly("preliminars", (
        "def es_primer(n):\n"
        "    \"\"\"Retorna True si l'enter n és primer, i False si no ho és.\"\"\"\n"
        "    if n < 2:\n"
        "        return False\n"
        "    d = 2\n"
        "    while d * d <= n:\n"
        "        if n % d == 0:\n"
        "            return False\n"
        "        d += 1\n"
        "    return True"))

    b.text(
        "## Pregunta 1 (1 punt)\n\n"
        "Definiu una funció `suma_xifres(n)` que retorni la suma de les xifres de l'enter $n \\ge 0$. "
        "Per exemple, `suma_xifres(1234)` ha de retornar $10$.")
    b.question("pregunta-1", 1, (
        "def suma_xifres(n):\n"
        "    ### BEGIN SOLUTION\n"
        "    # Per al professor: els estudiants no veuen aquesta regió (la solució), sinó un espai per\n"
        "    # respondre. Les proves de sota els arriben en una cel·la a part, sense les proves ocultes.\n"
        "    return sum(int(c) for c in str(n))\n"
        "    ### END SOLUTION\n"
        "\n"
        "### AUTOGRADER TESTS\n"
        "assert suma_xifres(1234) == 10, \"suma_xifres(1234) hauria de ser 10\"\n"
        "assert suma_xifres(0) == 0, \"suma_xifres(0) hauria de ser 0\"\n"
        "### BEGIN HIDDEN TESTS\n"
        "assert suma_xifres(9) == 9\n"
        "assert suma_xifres(1000001) == 2\n"
        "assert suma_xifres(99999) == 45\n"
        "### END HIDDEN TESTS"))

    b.text(
        "## Pregunta 2 (3 punts)\n\n"
        "Definiu una funció `divisors(n)` que retorni la llista, ordenada de menor a major, dels divisors positius de "
        "l'enter $n \\ge 1$. Per exemple, `divisors(12)` ha de retornar `[1, 2, 3, 4, 6, 12]`.")
    b.question("pregunta-2", 3, (
        "def divisors(n):\n"
        "    ### BEGIN SOLUTION\n"
        "    return [d for d in range(1, n + 1) if n % d == 0]\n"
        "    ### END SOLUTION\n"
        "\n"
        "### AUTOGRADER TESTS\n"
        "assert divisors(12) == [1, 2, 3, 4, 6, 12], \"divisors(12) hauria de ser [1, 2, 3, 4, 6, 12]\"\n"
        "### BEGIN HIDDEN TESTS\n"
        "# Puntuació parcial: si la cel·la acaba amb un nombre, aquesta és la puntuació de la pregunta\n"
        "# (de 0 als 3 punts que val). Un error en qualsevol prova dona 0 punts.\n"
        "nota = 0\n"
        "if divisors(1) == [1]:\n"
        "    nota += 1\n"
        "if divisors(17) == [1, 17]:\n"
        "    nota += 1\n"
        "if divisors(36) == [1, 2, 3, 4, 6, 9, 12, 18, 36]:\n"
        "    nota += 1\n"
        "nota\n"
        "### END HIDDEN TESTS"))

    b.text(
        "## Pregunta 3 (2 punts)\n\n"
        "Definiu la llista `quadrats` dels quadrats dels enters de l'$1$ al $10$, en ordre, i una funció `es_quadrat(n)` "
        "que retorni `True` si l'enter $n \\ge 0$ és un quadrat perfecte, i `False` si no ho és.")
    b.answer("pregunta-3", (
        "### BEGIN SOLUTION\n"
        "# Per al professor: aquí la resposta i les proves són cel·les separades, i cada cel·la de proves\n"
        "# té els seus punts. És útil quan una resposta té diverses parts que es puntuen per separat.\n"
        "quadrats = [k**2 for k in range(1, 11)]\n"
        "\n"
        "def es_quadrat(n):\n"
        "    k = 0\n"
        "    while k * k < n:\n"
        "        k += 1\n"
        "    return k * k == n\n"
        "### END SOLUTION"))
    b.tests("pregunta-3-quadrats", 1, (
        "assert len(quadrats) == 10, \"quadrats hauria de tenir 10 elements\"\n"
        "### BEGIN HIDDEN TESTS\n"
        "assert quadrats == [1, 4, 9, 16, 25, 36, 49, 64, 81, 100]\n"
        "### END HIDDEN TESTS"))
    b.tests("pregunta-3-es-quadrat", 1, (
        "assert es_quadrat(49), \"49 és un quadrat\"\n"
        "assert not es_quadrat(50), \"50 no és un quadrat\"\n"
        "### BEGIN HIDDEN TESTS\n"
        "assert es_quadrat(0) and es_quadrat(1)\n"
        "assert [n for n in range(200) if es_quadrat(n)] == [k**2 for k in range(15)]\n"
        "### END HIDDEN TESTS"))

    b.choice("pregunta-4", 1,
             "## Pregunta 4 (1 punt)\n\n"
             "Quin és el valor de $\\displaystyle\\sum_{k=1}^{10} k$?\n\n"
             "*Una resposta incorrecta resta 1/3 de punt; si no responeu, no resta res.*",
             ["45", "55", "100", "110"], 1)

    b.written("pregunta-5", 1,
              "## Pregunta 5 (1 punt)\n\n"
              "Demostreu que $\\sqrt{2}$ és un nombre irracional. Escriviu la resposta en aquesta cel·la.",
              "Suposem que $\\sqrt{2} = p/q$, amb $p$ i $q$ enters positius sense factors comuns. Aleshores "
              "$p^2 = 2q^2$, de manera que $p^2$ és parell, i per tant $p$ també ho és: $p = 2r$. Llavors $4r^2 = 2q^2$, "
              "és a dir, $q^2 = 2r^2$, i $q$ també és parell, en contra de la hipòtesi. Per tant $\\sqrt{2}$ és "
              "irracional.")

    b.text(
        "## Pregunta 6 (1 punt)\n\n"
        "Escriviu una funció **recursiva** `fibonacci(n)` que retorni l'$n$-èsim nombre de Fibonacci "
        "($F_0 = 0$, $F_1 = 1$, $F_{n} = F_{n-1} + F_{n-2}$). Aquesta pregunta es corregeix a mà: es valorarà que la "
        "funció sigui recursiva i que el codi sigui clar i estigui comentat.")
    b.manual_code("pregunta-6", 1, (
        "### BEGIN SOLUTION\n"
        "def fibonacci(n):\n"
        "    \"\"\"El n-èsim nombre de Fibonacci.\"\"\"\n"
        "    # els casos base: F(0) = 0 i F(1) = 1\n"
        "    if n < 2:\n"
        "        return n\n"
        "    return fibonacci(n - 1) + fibonacci(n - 2)\n"
        "### END SOLUTION"))

    b.task("pregunta-7", 1,
           "## Pregunta 7 (1 punt)\n\n"
           "Comproveu que tot nombre parell entre $4$ i $1000$ és suma de dos nombres primers (podeu fer servir la "
           "funció `es_primer`), i comenteu el resultat. Feu servir les cel·les de sota, i afegiu-ne tantes com "
           "calgui, de codi o de text. Aquesta pregunta es corregeix a mà.")
    b.code("")
    b.write()


def manual():
    b = Builder("ca_manual")
    b.text(
        "# Títol de la tasca\n\n"
        "Responeu cada pregunta a la cel·la que hi ha a sota de l'enunciat o, si s'indica, en les cel·les que calgui. "
        "Totes les preguntes es corregeixen a mà: es valorarà tant el resultat com l'explicació.")

    b.written("pregunta-1", 2,
              "## Pregunta 1 (2 punts)\n\n"
              "Enuncieu el teorema fonamental de l'aritmètica.",
              "Tot enter $n \\ge 2$ es pot escriure com a producte de nombres primers, i aquesta descomposició és "
              "única llevat de l'ordre dels factors.")

    b.written("pregunta-2", 3,
              "## Pregunta 2 (3 punts)\n\n"
              "Demostreu que hi ha infinits nombres primers.",
              "Suposem que només n'hi ha un nombre finit, $p_1, \\dots, p_k$, i considerem $N = p_1 \\cdots p_k + 1$. "
              "Com que $N \\ge 2$, té algun divisor primer $p$, que ha de ser algun dels $p_i$. Però aleshores $p$ "
              "divideix $N - p_1 \\cdots p_k = 1$, cosa impossible. Per tant hi ha infinits primers.")

    b.text(
        "## Pregunta 3 (2 punts)\n\n"
        "Escriviu una funció `mcd(a, b)` que calculi el màxim comú divisor de dos enters positius amb l'algorisme "
        "d'Euclides, sense fer servir funcions ja fetes (com `gcd`). Es valorarà que sigui correcta i que el codi sigui "
        "clar i estigui comentat.")
    b.manual_code("pregunta-3", 2, (
        "### BEGIN SOLUTION\n"
        "def mcd(a, b):\n"
        "    \"\"\"El màxim comú divisor de a i b, per l'algorisme d'Euclides.\"\"\"\n"
        "    # mcd(a, b) = mcd(b, a mod b), i mcd(a, 0) = a\n"
        "    while b != 0:\n"
        "        a, b = b, a % b\n"
        "    return a\n"
        "### END SOLUTION"))

    b.task("pregunta-4", 3,
           "## Pregunta 4 (3 punts)\n\n"
           "Calculeu els $30$ primers nombres de Fibonacci ($F_0 = 0$, $F_1 = 1$, $F_{n} = F_{n-1} + F_{n-2}$) i "
           "estudieu quins són parells. Quina regularitat hi observeu? Demostreu-la. Feu servir les cel·les de sota, i "
           "afegiu-ne tantes com calgui, de codi o de text.")
    b.code("")
    b.text("*Escriviu aquí la vostra explicació.*")
    b.write()


def quiz():
    b = Builder("ca_test")
    b.text(
        "# Qüestionari\n\n"
        "Cada pregunta té **una sola resposta correcta**. Feu clic a l'opció que trieu. Si no veieu les opcions com a "
        "botons, substituïu a la cel·la de la pregunta la línia que hi ha sota de les opcions per la lletra triada, "
        "per exemple `answer = \"B\"`.\n\n"
        "Cada pregunta val 1 punt. Una resposta incorrecta **resta** $1/(n-1)$ punts, on $n$ és el nombre d'opcions de "
        "la pregunta (1/3 de punt si n'hi ha quatre, 1 punt si n'hi ha dues); una pregunta sense resposta no resta res.")
    questions = [
        ("Quin és el valor de $\\displaystyle\\lim_{x \\to 0} \\frac{\\sin x}{x}$?",
         ["0", "1", "∞", "No existeix"], 1),
        ("Quants divisors positius té el nombre $12$?",
         ["4", "5", "6", "12"], 2),
        ("Quina de les funcions següents és derivable a $x = 0$?",
         ["|x|", "x·|x|", "√|x|", "Cap de les anteriors"], 1),
        ("Sigui $A$ una matriu $3 \\times 3$ amb $\\det A = 2$. Quant val $\\det(2A)$?",
         ["4", "6", "8", "16"], 3),
        ("Quin és el residu de la divisió de $2^{10}$ entre $7$?",
         ["1", "2", "4", "6"], 1),
        ("Quina d'aquestes afirmacions és certa per a tot enter $n$?",
         ["n² − n és parell", "n² + 1 és senar", "n³ − n és múltiple de 4", "n² és senar"], 0),
        ("La sèrie $\\displaystyle\\sum_{n \\ge 1} \\frac{1}{n}$ és convergent.",
         ["Cert", "Fals"], 1),
        ("Quantes solucions reals té l'equació $x^3 = x$?",
         ["1", "2", "3", "Infinites"], 2),
        ("Quina és la derivada de $f(x) = e^{x^2}$?",
         ["e^(x²)", "2x·e^(x²)", "x²·e^(x² − 1)", "2·e^(x²)"], 1),
        ("Quin és el valor de l'expressió de Python `7 // 2 + 7 % 2`?",
         ["3", "3.5", "4", "4.5"], 2),
    ]
    for number, (text, options, correct) in enumerate(questions, 1):
        b.choice("pregunta-{}".format(number), 1, "### Pregunta {}\n\n{}".format(number, text), options, correct)
    b.write()


if __name__ == "__main__":
    blank()
    every_type()
    manual()
    quiz()
