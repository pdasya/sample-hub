"""Reading a chemical formula, also a general one with variables such as Bi2-xSbxTe3.

It can consist of several substances: (1-x)PbTe-xSrTe, SnSe:Na or Bi2Te3 + 1 wt% Cu.
"""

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
_PLAIN = str.maketrans(
    "₀₁₂₃₄₅₆₇₈₉₊₋₍₎ₓ−–—\u2010\u2011\u2012\u00a0\u2009\u202f•∙⋅",
    "0123456789+-()x------   ···",
)

_CLOSING = {"(": ")", "[": "]"}
_CYRILLIC = re.compile("[\u0400-\u052f]")
_SYMBOL = re.compile("[A-Z][a-z]?")
_NUMBER = re.compile(r"[0-9]+(?:\.[0-9]+)?")
_GREEK = "Δα-ωϕϵ"
# No symbol of an element that starts with another one ends in x, y or z, so Sbx is always Sb and x.
# Any other letter needs an underscore before it, or a mistyped symbol would pass as a variable.
_VARIABLE = re.compile(f"[xyz{_GREEK}]")
_MARKED_VARIABLE = re.compile(f"[a-z{_GREEK}]")
_BRACKETED_AMOUNT = re.compile(f"\\(+[0-9a-z{_GREEK}]")
_COEFFICIENT = rf"(?:\([^()]*\)|[0-9xyz{_GREEK}./])+"
_UNIT_OF_SHARE = r"(?:(?:wt|weight|mass|at|mol|vol)\.? ?)?%"
_PERCENT = re.compile(rf" *{_UNIT_OF_SHARE}")
# A sign and then a share, as in +1wt%Cu.
_SHARE_AHEAD = re.compile(rf"[+-]{_COEFFICIENT} *{_UNIT_OF_SHARE}")
# A sign and then a substance with a number before it, as in -xSrTe.
_SUBSTANCE_AHEAD = re.compile(rf"[+-]({_COEFFICIENT})[A-Z(\[]")
_LETTER = re.compile(f"[a-z{_GREEK}]")
# The name of a phase, as in β-Zn4Sb3.
_PHASE = re.compile(r"[α-ω]'?-(?=[A-Z(\[])")
# Far above real use. Without a limit, a row of brackets would exhaust the stack of calls.
_MAX_DEPTH = 10


class FormulaProblem(StrEnum):
    UNKNOWN_ELEMENT = "formula_unknown_element"
    UNKNOWN_VARIABLE = "formula_unknown_variable"
    # Cyrillic В, С, Т and х look like Latin letters, so nobody finds them without being told.
    CYRILLIC_LETTER = "formula_cyrillic_letter"
    BRACKET = "formula_bracket"
    AMOUNT = "formula_amount"
    MISSING_SUBSTANCE = "formula_missing_substance"
    DECIMAL_COMMA = "formula_decimal_comma"
    CHARACTER = "formula_character"


class FormulaError(ValueError):
    """`position` counts the characters from 0."""

    def __init__(self, problem: FormulaProblem, position: int, message: str) -> None:
        super().__init__(message)
        self.problem = problem
        self.position = position


def check_formula(formula: str) -> list[str]:
    """The substances as typed, without the number or share before each. Raises FormulaError if the
    formula cannot be read.

    Brackets can be nested, and (Bi,Sb) means a site that several elements share. An amount can be
    written as 2-x, (2-x), _2-x or _{2-x}, and with subscript characters.

    A substance can have a number or a share before it, and follows the one before it after a plus,
    a minus, a dot as in CuSO4·5H2O, or a colon for doping. Between amounts, 3-x is part of the
    amount in Bi2Te3-xSex. It separates two substances if there is a space before the sign, if an
    element or a percentage follows, or if x is also in the number before the first substance, as
    in (1-x)Bi2Te3-xSb2Te3. Spaces inside brackets mean nothing.
    """
    cyrillic = _CYRILLIC.search(formula)
    if cyrillic:
        raise FormulaError(
            FormulaProblem.CYRILLIC_LETTER,
            cyrillic.start(),
            f"{cyrillic[0]!r} is a Cyrillic letter",
        )
    text, positions = _without_spaces_in_brackets(formula.translate(_PLAIN))
    try:
        spans = _Reader(text).read()
    except FormulaError as error:
        raise FormulaError(error.problem, positions[error.position], str(error)) from None
    return [formula[positions[start] : positions[end - 1] + 1] for start, end in spans]


def _without_spaces_in_brackets(text: str) -> tuple[str, list[int]]:
    """Also the position in `text` of each character that is left, and of the end."""
    depth = 0
    positions = []
    for position, character in enumerate(text):
        if character in "([{":
            depth += 1
        elif character in ")]}":
            depth -= 1
        if character != " " or depth <= 0:
            positions.append(position)
    return "".join(text[position] for position in positions), [*positions, len(text)]


class _Reader:
    """Goes through the text once. Each method reads one part and moves `position` behind it."""

    def __init__(self, text: str) -> None:
        self.text = text
        self.position = 0
        self.depth = 0
        self.variable = _VARIABLE
        # Inside a substance a sign can also start the next one, see `check_formula()`.
        self.is_in_substance = False
        # The number before the substance, unless it is a share, and all variables in such numbers.
        self.coefficient = ""
        self.coefficient_variables: set[str] = set()

    def read(self) -> list[tuple[int, int]]:
        """Where each substance starts and ends."""
        separators = {"+", "-", "·", ":"}
        substances = [self._read_substance(before=0)]
        while self.position < len(self.text):
            end = self.position
            self._skip_spaces()
            before, separator = self.position, self._next()
            if separator not in separators:
                self.position = end
                raise self._unexpected()
            # Several dopants: SnSe:Na,Ag.
            separators = {"+", "-", "·", ":"} | ({","} if separator in {":", ","} else set())
            self.position += 1
            self._skip_spaces()
            substances.append(self._read_substance(before))
        return substances

    def _read_substance(self, before: int) -> tuple[int, int]:
        """Such as PbTe, xSrTe, (1-x)PbTe or 1 wt% Cu. `before` is what comes before it."""
        self.coefficient = ""
        if self._starts_factor() and not _PHASE.match(self.text, self.position):
            before = self.position
            self._read_sum(before)
            percent = _PERCENT.match(self.text, self.position)
            if percent:
                self.position = percent.end()
            else:
                self.coefficient = self.text[before : self.position]
                self.coefficient_variables.update(_LETTER.findall(self.coefficient))
            self._skip_spaces()
        start = self.position
        phase = _PHASE.match(self.text, self.position)
        if phase:
            self.position = phase.end()
        first = self.position
        self.is_in_substance = True
        self._read_parts()
        self.is_in_substance = False
        if self.position == first:
            if self._next():
                raise self._unexpected()
            raise self._error(FormulaProblem.MISSING_SUBSTANCE, "A substance is missing", before)
        return start, self.position

    def _skip_spaces(self) -> None:
        while self._next() == " ":
            self.position += 1

    def _next(self) -> str:
        return self.text[self.position : self.position + 1]

    def _error(
        self, problem: FormulaProblem, message: str, position: int | None = None
    ) -> FormulaError:
        return FormulaError(problem, self.position if position is None else position, message)

    def _read_parts(self) -> None:
        """Elements and groups, each with its amount."""
        while True:
            if self._next() in _CLOSING:
                self._read_group()
            elif self._next().isascii() and self._next().isupper():
                self._read_element()
            else:
                return
            self._read_amount()

    def _open(self) -> int:
        self.depth += 1
        if self.depth > _MAX_DEPTH:
            raise self._error(FormulaProblem.BRACKET, "Too many brackets inside one another")
        self.position += 1
        return self.position - 1

    def _close(self, opened: int, closing: str, problem: FormulaProblem) -> None:
        if not self._next():
            raise self._error(FormulaProblem.BRACKET, "The bracket is never closed", opened)
        if self._next() != closing:
            if self._next() in {")", "]", "}"}:
                raise self._error(FormulaProblem.BRACKET, f"Expected {closing!r}")
            if problem == FormulaProblem.CHARACTER:
                raise self._unexpected()
            raise self._error(problem, f"{self._next()!r} does not belong into an amount")
        self.depth -= 1
        self.position += 1

    def _read_group(self) -> None:
        closing = _CLOSING[self._next()]
        opened = self._open()
        while True:
            start = self.position
            self._read_parts()
            if self.position == start:
                if self._next() == closing:
                    raise self._error(FormulaProblem.BRACKET, "Something is missing here")
                break
            if self._next() != ",":
                break
            self.position += 1
        self._close(opened, closing, FormulaProblem.CHARACTER)

    def _read_element(self) -> None:
        symbol = _SYMBOL.match(self.text, self.position)
        assert symbol is not None
        if symbol[0] in ELEMENTS:
            self.position = symbol.end()
        elif self._next() in ELEMENTS and _VARIABLE.match(symbol[0], 1):
            self.position += 1
        else:
            raise self._error(FormulaProblem.UNKNOWN_ELEMENT, f"There is no element {symbol[0]!r}")

    def _read_amount(self) -> None:
        """Nothing if there is none."""
        if self._next() == "_":
            self.variable = _MARKED_VARIABLE
            self.position += 1
            if self._next() == "{":
                opened = self._open()
                self._read_sum(before=opened)
                self._close(opened, "}", FormulaProblem.AMOUNT)
            else:
                self._read_sum(before=self.position - 1)
            self.variable = _VARIABLE
        elif self._starts_factor():
            self._read_sum(before=self.position)

    def _starts_factor(self) -> bool:
        return bool(
            _NUMBER.match(self.text, self.position)
            or self.variable.match(self.text, self.position)
            or _BRACKETED_AMOUNT.match(self.text, self.position)
        )

    def _read_sum(self, before: int) -> None:
        """Such as 2-x. `before` is the character that needs an amount after it."""
        while True:
            self._read_product(before)
            if self._next() not in {"+", "-", "±"} or self._separates_substances():
                return
            before = self.position
            self.position += 1

    def _separates_substances(self) -> bool:
        if not self.is_in_substance or self.depth:
            return False
        after = self.text[self.position + 1 : self.position + 2]
        if self._next() == "±":
            return False
        if after in {"", " ", "["} or (after.isascii() and after.isupper()):
            return True
        if after == "(" and not _BRACKETED_AMOUNT.match(self.text, self.position + 1):
            return True
        if _SHARE_AHEAD.match(self.text, self.position):
            return True
        ahead = _SUBSTANCE_AHEAD.match(self.text, self.position)
        if not self.coefficient or not ahead:
            return False
        variables = set(_LETTER.findall(ahead[1]))
        return not variables or not variables.isdisjoint(self.coefficient_variables)

    def _read_product(self, before: int) -> None:
        """Such as 3, 0.2x, 2(1-x), x(1-y) or (1-x)/2."""
        if not self._starts_factor():
            if self._next().isascii() and self._next().islower():
                raise self._error(
                    FormulaProblem.UNKNOWN_VARIABLE,
                    f"The variable {self._next()!r} needs an underscore before the amount",
                )
            raise self._error(
                FormulaProblem.AMOUNT,
                f"No number or variable after {self.text[before]!r}",
                before,
            )
        self._read_number()
        while True:
            if self._next() == "/":
                self.position += 1
                if not self._read_number():
                    raise self._error(
                        FormulaProblem.AMOUNT, "No number after '/'", self.position - 1
                    )
            elif self.variable.match(self.text, self.position):
                self.position += 1
            elif _BRACKETED_AMOUNT.match(self.text, self.position):
                opened = self._open()
                self._read_sum(before=opened)
                self._close(opened, ")", FormulaProblem.AMOUNT)
            else:
                return

    def _read_number(self) -> bool:
        number = _NUMBER.match(self.text, self.position)
        if number is None:
            return False
        self.position = number.end()
        after = self.text[self.position + 1 : self.position + 2]
        if self._next() == "," and after.isdigit():
            raise self._error(FormulaProblem.DECIMAL_COMMA, "Decimals are written with a point")
        return True

    def _unexpected(self) -> FormulaError:
        character = self._next()
        if character in {")", "]"}:
            return self._error(FormulaProblem.BRACKET, f"No open bracket for {character!r}")
        # Right after an element, as in PbmTe.
        if _LETTER.match(character) and self.text[: self.position][-1:].isalpha():
            return self._error(
                FormulaProblem.UNKNOWN_VARIABLE,
                f"The variable {character!r} needs an underscore before it",
            )
        if character in {"+", "-", "±", "_", ".", "/"} and self.position > 0:
            return self._error(
                FormulaProblem.AMOUNT, f"{character!r} is not part of an amount here"
            )
        return self._error(FormulaProblem.CHARACTER, f"An element cannot start with {character!r}")
