"""Reading a chemical formula, also a general one with variables such as Bi2-xSbxTe3."""

import re
from enum import StrEnum

ELEMENTS = frozenset(
    """
    H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br
    Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho
    Er Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es
    Fm Md No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og
    """.split()
)

# One character for one, so that a position in the result is also one in the typed text.
_PLAIN = str.maketrans("₀₁₂₃₄₅₆₇₈₉₊₋₍₎ₓ−–", "0123456789+-()x--")

_CLOSING = {"(": ")", "[": "]"}

_CYRILLIC = re.compile("[\u0400-\u052f]")
_SYMBOL = re.compile("[A-Z][a-z]?")


class FormulaProblem(StrEnum):
    UNKNOWN_ELEMENT = "formula_unknown_element"
    # Cyrillic В, С, Т and х look like Latin letters, so nobody finds them without being told.
    CYRILLIC_LETTER = "formula_cyrillic_letter"
    BRACKET = "formula_bracket"
    AMOUNT = "formula_amount"
    DECIMAL_COMMA = "formula_decimal_comma"
    CHARACTER = "formula_character"


class FormulaError(ValueError):
    """`position` counts the characters from 0."""

    def __init__(self, problem: FormulaProblem, position: int, message: str) -> None:
        super().__init__(message)
        self.problem = problem
        self.position = position


def _amount_pattern(variable: str) -> str:
    """A sum such as 3, 0.5, 2-x, 1-x-y, 0.2x, x/2 or 2(1-x)."""
    number = r"[0-9]+(?:\.[0-9]+)?"
    term = rf"(?:{number}{variable}?|{variable})(?:/{number})?"
    terms = rf"{term}(?:[+-]{term})*"
    item = rf"(?:(?:{number})?\({terms}\)|{term})"
    return rf"{item}(?:[+-]{item})*"


# No symbol of an element that starts with another one ends in x, y or z, so Sbx is always Sb and x.
# Any other letter needs an underscore before it, or a mistyped symbol would pass as a variable.
_AMOUNT = re.compile(_amount_pattern("[xyzα-ω]"))
_MARKED_VARIABLE = "[a-zα-ω]"
_MARKED_AMOUNT = re.compile(
    rf"_(?:\{{{_amount_pattern(_MARKED_VARIABLE)}\}}|{_amount_pattern(_MARKED_VARIABLE)})"
)


def check_formula(formula: str) -> None:
    """Raises FormulaError if it cannot be read.

    Brackets can be nested. An amount can be written as 2-x, (2-x), _2-x or _{2-x}, and with
    subscript characters.
    """
    cyrillic = _CYRILLIC.search(formula)
    if cyrillic:
        raise FormulaError(
            FormulaProblem.CYRILLIC_LETTER,
            cyrillic.start(),
            f"{cyrillic[0]!r} is a Cyrillic letter",
        )
    text = formula.translate(_PLAIN)
    open_brackets: list[int] = []
    position = 0
    while position < len(text):
        character = text[position]
        if character in _CLOSING:
            open_brackets.append(position)
            position += 1
            continue
        if character in _CLOSING.values():
            if not open_brackets or _CLOSING[text[open_brackets[-1]]] != character:
                raise FormulaError(
                    FormulaProblem.BRACKET, position, f"No open bracket for {character!r}"
                )
            if open_brackets.pop() == position - 1:
                raise FormulaError(
                    FormulaProblem.BRACKET, position, "There is nothing in the brackets"
                )
            position += 1
        else:
            position += len(_read_element(text, position))
        position = _skip_amount(text, position)
    if open_brackets:
        raise FormulaError(FormulaProblem.BRACKET, open_brackets[-1], "The bracket is never closed")


def _read_element(text: str, position: int) -> str:
    character = text[position]
    if character == "," and text[position - 1 : position].isdigit():
        raise FormulaError(
            FormulaProblem.DECIMAL_COMMA, position, "Decimals are written with a point"
        )
    if character in "+-_./" and position > 0:
        raise FormulaError(
            FormulaProblem.AMOUNT, position, f"No number or variable after {character!r}"
        )
    symbol = _SYMBOL.match(text, position)
    if symbol is None:
        raise FormulaError(
            FormulaProblem.CHARACTER, position, f"An element cannot start with {character!r}"
        )
    if symbol[0] in ELEMENTS:
        return symbol[0]
    if character in ELEMENTS and symbol[0][1:] in {"x", "y", "z"}:
        return character
    raise FormulaError(
        FormulaProblem.UNKNOWN_ELEMENT, position, f"There is no element {symbol[0]!r}"
    )


def _skip_amount(text: str, position: int) -> int:
    amount = _AMOUNT.match(text, position) or _MARKED_AMOUNT.match(text, position)
    return amount.end() if amount else position
