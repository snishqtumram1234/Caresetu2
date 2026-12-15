"""Reference lookups: generic, brand, alias, component; hospital-only flag; whole-word finder."""

from caresetu import reference


def test_brand_alias_generic_lookup() -> None:
    assert reference.lookup("Glycomet") == "metformin"
    assert reference.lookup("pantocid") == "pantoprazole"
    assert reference.lookup("Frusemide") == "furosemide"
    assert reference.lookup("Shelcal") == "calcium carbonate + vitamin d3"
    assert reference.lookup("not a drug") is None


def test_hospital_only_drugs_are_not_discharge_drugs() -> None:
    assert not reference.is_discharge_drug("ceftriaxone")
    assert not reference.is_discharge_drug("magnesium sulphate")
    assert reference.is_discharge_drug("metformin")
    n_hospital = sum(not d.discharge for d in reference.load_drugs().values())
    assert n_hospital == 10


def test_find_drugs_longest_whole_word() -> None:
    hits = reference.find_drugs("1) T. Pan 40 OD x 5/7 ; Tab. Metoprolol Succinate ER 25 mg; panic")
    assert [(h.text, h.generic) for h in hits] == [
        ("Pan", "pantoprazole"),
        ("Metoprolol Succinate", "metoprolol succinate"),
    ]


def test_find_drugs_combination_and_brand_with_hyphen() -> None:
    hits = reference.find_drugs("Tab. Iron + Folic acid (IFA) 1 tab ; Tab. Taxim-O 200 mg")
    gens = [h.generic for h in hits]
    assert "ferrous sulphate + folic acid" in gens and "cefixime" in gens
