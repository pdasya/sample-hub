import pytest

from sample_hub_api.shared.formula import FormulaError, FormulaProblem, check_formula


@pytest.mark.parametrize(
    "formula",
    [
        "Bi2Te3",
        "Bi2-xSbxTe3",
        "Ga_xCoSb₃₋ₓTe_x",
        "Ga_xCoSb3−xTe_x",
        "Bi_{2-x}Sb_xTe_3",
        "Bi(2-x)Sb(x)Te3",
        "(Bi1-xSbx)2(Te1-ySey)3",
        "Bi2(1-x)Sb2xTe3",
        "Mg3.2Bi1.5Sb0.5",
        "[Co4]Sb12",
        "Bi2Te3-δ",
        "Pb1-x-yNaxSryTe",
        "Bi2-x/2Te3",
        "Bi_{2-a}Sb_aTe3",
        "K_{2(1-a)}Se",
        "Dy2O3",
        "Bi(1-x)/2Te3",
        "Pb(1-x)(1-y)NaxTe",
        "Bix(1-y)Te",
        "Bi_{(1-a)/2}Te",
        "Bi_2-aSb_aTe3",
        "(Bi,Sb)2(Te,Se1-x)3",
        "La1-xSrxMnO3±δ",
        "Bi2Te3-Δ",
        "Bi2‐xTe3",
        "Bi2Te3 + 1 wt% Cu",
        "Bi2Te3+1wt.%Cu",
        "Bi2-xSbxTe3 + y at.% Na + 0.5 vol% SiC",
        "Bi2Te3 + (1-x) mol % ZnO",
        "Bi2Te3 – 2% Cu",
        "(1-x)PbTe-xSrTe",
        "(1-x)Bi2Te3-xSb2Te3",
        "(1-x-y)PbTe–xSrTe–yNa2Te",
        "0.9PbTe-0.1(Pb,Sr)Se",
        "Bi2Te3-Sb2Te3",
        "GeTe-(Ag,Sb)Te2",
        "SnSe:Na",
        "SnSe:Na,Ag",
        "SnSe: 2 at.% Na, 1 at.% Ag",
        "CuSO4·5H2O",
        "Coy",
    ],
)
def test_reads(formula: str) -> None:
    check_formula(formula)


@pytest.mark.parametrize(
    ("formula", "problem", "position"),
    [
        ("BiXx", FormulaProblem.UNKNOWN_ELEMENT, 2),
        # Not boron with a variable t.
        ("Bt2", FormulaProblem.UNKNOWN_ELEMENT, 0),
        ("Bi2Тe3", FormulaProblem.CYRILLIC_LETTER, 3),
        ("Bi2-хSbxTe3", FormulaProblem.CYRILLIC_LETTER, 4),
        ("(Bi2Te3", FormulaProblem.BRACKET, 0),
        ("Bi2)Te3", FormulaProblem.BRACKET, 3),
        ("(Bi2]Te3", FormulaProblem.BRACKET, 4),
        ("Bi()2", FormulaProblem.BRACKET, 3),
        ("Bi_Te3", FormulaProblem.AMOUNT, 2),
        ("Bi1.Te3", FormulaProblem.AMOUNT, 3),
        ("Bi0,5Sb1,5Te3", FormulaProblem.DECIMAL_COMMA, 3),
        ("Bi(1,5)Te3", FormulaProblem.DECIMAL_COMMA, 4),
        ("Bi_{0,5}Te3", FormulaProblem.DECIMAL_COMMA, 5),
        ("Bi(2-x", FormulaProblem.BRACKET, 2),
        ("Bi_{2-x", FormulaProblem.BRACKET, 3),
        ("Bi(2-x]Te3", FormulaProblem.BRACKET, 6),
        ("Bi(2-xTe3)", FormulaProblem.AMOUNT, 6),
        ("Bix/Te3", FormulaProblem.AMOUNT, 3),
        ("Bi2-aSb_aTe3", FormulaProblem.UNKNOWN_VARIABLE, 4),
        ("AgPbmSbTe2", FormulaProblem.UNKNOWN_VARIABLE, 4),
        # Counted in the text with its spaces.
        ("(Bi, Sb)2Xx", FormulaProblem.UNKNOWN_ELEMENT, 9),
        ("Bi,Sb", FormulaProblem.CHARACTER, 2),
        ("(Bi,)2Te3", FormulaProblem.BRACKET, 4),
        ("(((((((((((Bi)))))))))))", FormulaProblem.BRACKET, 10),
        ("(Bi2-Te3)2", FormulaProblem.AMOUNT, 4),
        ("Bi2-", FormulaProblem.MISSING_SUBSTANCE, 3),
        ("Bi2Te3 + ", FormulaProblem.MISSING_SUBSTANCE, 7),
        ("Bi2Te3 + 1 wt%", FormulaProblem.MISSING_SUBSTANCE, 9),
        ("SnSe:", FormulaProblem.MISSING_SUBSTANCE, 4),
        ("Bi2Te3 + 1,5 wt% Cu", FormulaProblem.DECIMAL_COMMA, 10),
        ("Bi2Te3 + 1 wt Cu", FormulaProblem.CHARACTER, 11),
        ("Bi2Te3 ++ Cu", FormulaProblem.AMOUNT, 8),
        ("SnSe,Na", FormulaProblem.CHARACTER, 4),
        ("Bi2 Te3", FormulaProblem.CHARACTER, 3),
        ("bi2te3", FormulaProblem.CHARACTER, 0),
    ],
)
def test_says_why_and_where_it_cannot_be_read(
    formula: str, problem: FormulaProblem, position: int
) -> None:
    with pytest.raises(FormulaError) as error:
        check_formula(formula)

    assert (error.value.problem, error.value.position) == (problem, position)


@pytest.mark.parametrize(
    "formula", ["(" * 200, "Bi(" + "1" * 196, "Bi" + "2(1-x)+" * 28, "Bi" + "(1" * 99]
)
def test_a_long_wrong_formula_is_refused_at_once(formula: str) -> None:
    with pytest.raises(FormulaError):
        check_formula(formula)


@pytest.mark.parametrize(
    ("formula", "substances"),
    [
        ("Bi2Te3-xSex", ["Bi2Te3-xSex"]),
        ("YBa2Cu3O6+x", ["YBa2Cu3O6+x"]),
        ("(1-x)Bi2Te3-xSb2Te3", ["Bi2Te3", "Sb2Te3"]),
        ("Bi2Te3 - xSb2Te3", ["Bi2Te3", "Sb2Te3"]),
        ("Bi2Te3+1wt%Cu", ["Bi2Te3", "Cu"]),
        ("Bi_{2-x}Te₃-Cu", ["Bi_{2-x}Te₃", "Cu"]),
        ("SnSe: 2 at.% Na, Ag0.01", ["SnSe", "Na", "Ag0.01"]),
        ("CuSO4·5H2O", ["CuSO4", "H2O"]),
        ("Bi2Te3-x + 1 wt% Cu", ["Bi2Te3-x", "Cu"]),
        ("Bi2Te3-x+1%Cu", ["Bi2Te3-x", "Cu"]),
        ("SnSe1-x:1%Na", ["SnSe1-x", "Na"]),
        ("YBa2Cu3O7-δ + 5 wt% Ag", ["YBa2Cu3O7-δ", "Ag"]),
        ("Bi2Te3+xwt%Cu", ["Bi2Te3", "Cu"]),
        ("Bi2Te3-(1-x) mol % ZnO", ["Bi2Te3", "ZnO"]),
        ("Bi2Te3 + 1 wt% TiO2-δ", ["Bi2Te3", "TiO2-δ"]),
        ("Bi0.5Sb1.5Te3 + 1 mass% Cu2-xSe", ["Bi0.5Sb1.5Te3", "Cu2-xSe"]),
        ("(1-x)SrTiO3-δ", ["SrTiO3-δ"]),
        ("(1-x)SrTiO3-x", ["SrTiO3-x"]),
        ("(1-x)Cu2Se1-ySy-xCuInSe2", ["Cu2Se1-ySy", "CuInSe2"]),
        ("0.9Cu2-xSe-0.1BiCuSeO", ["Cu2-xSe", "BiCuSeO"]),
        ("0.9Bi2Te3-0.1Sb2Te3", ["Bi2Te3", "Sb2Te3"]),
        ("Bi2Te3 — 1 wt% Cu", ["Bi2Te3", "Cu"]),
        ("β-Zn4Sb3 + 1% α-Al2O3", ["β-Zn4Sb3", "α-Al2O3"]),
        ("(1 - x)PbTe-x(Sr, Ca)Te", ["PbTe", "(Sr, Ca)Te"]),
        ("(1-x)Bi_2Te_3-xSb_2Te_3", ["Bi_2Te_3", "Sb_2Te_3"]),
        ("Bi_2Te_3-Sb_2Te_3", ["Bi_2Te_3", "Sb_2Te_3"]),
        ("Bi_2-aSb_aTe3", ["Bi_2-aSb_aTe3"]),
    ],
)
def test_tells_a_sign_in_an_amount_from_one_between_substances(
    formula: str, substances: list[str]
) -> None:
    assert check_formula(formula) == substances
