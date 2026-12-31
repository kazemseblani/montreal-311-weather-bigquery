import csv

import pytest

from weather311.load_311 import KEEP_COLUMNS, column_indexes, trim_csv

SOURCE_HEADER = ["ID_UNIQUE", "NATURE", "ACTI_NOM", "RUE", "ARRONDISSEMENT", "UNITE_RESP_PARENT",
                 "PROVENANCE_ORIGINALE", "DDS_DATE_CREATION", "DERNIER_STATUT", "DATE_DERNIER_STATUT"]


def write_source(path, rows, header=SOURCE_HEADER, encoding="utf-8"):
    with path.open("w", newline="", encoding=encoding) as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(rows)


def read_rows(path):
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_column_indexes_follow_the_keep_order_not_the_source_order():
    header = list(reversed(KEEP_COLUMNS)) + ["RUE"]
    assert column_indexes(header) == list(reversed(range(len(KEEP_COLUMNS))))


def test_column_indexes_name_every_missing_column():
    with pytest.raises(ValueError, match="DERNIER_STATUT.*ACTI_NOM|ACTI_NOM.*DERNIER_STATUT"):
        column_indexes(["ID_UNIQUE", "NATURE"])


def test_trim_csv_keeps_only_the_wanted_columns_and_drops_addresses(tmp_path):
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    write_source(source, [["1", "Requete", "Chalet de parc", "123 Rue Secrete", "Ville-Marie", "Unite A",
                           "Téléphone", "2025-01-01T05:21:51", "Terminée", "2025-01-02T13:41:50"]])
    assert trim_csv(source, target) == 1
    rows = read_rows(target)
    assert rows[0] == KEEP_COLUMNS
    assert rows[1] == ["1", "Requete", "Chalet de parc", "Ville-Marie", "Unite A",
                       "Téléphone", "2025-01-01T05:21:51", "Terminée", "2025-01-02T13:41:50"]
    assert "123 Rue Secrete" not in target.read_text(encoding="utf-8")


def test_trim_csv_preserves_commas_quotes_and_line_breaks_inside_fields(tmp_path):
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    tricky = 'Arbre, "dangereux"\nrue bloquée'
    write_source(source, [["2", "Requete", tricky, "", "Verdun", "U", "Courriel", "2025-01-02T00:00:00", "", ""]])
    trim_csv(source, target)
    assert read_rows(target)[1][2] == tricky


def test_trim_csv_pads_short_rows_instead_of_failing(tmp_path):
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    write_source(source, [["3", "Information"]])
    assert trim_csv(source, target) == 1
    assert read_rows(target)[1][:2] == ["3", "Information"]
    assert len(read_rows(target)[1]) == len(KEEP_COLUMNS)


def test_trim_csv_reads_a_file_that_starts_with_a_byte_order_mark(tmp_path):
    source, target = tmp_path / "in.csv", tmp_path / "out.csv"
    write_source(source, [["4"] + [""] * 9], encoding="utf-8-sig")
    assert trim_csv(source, target) == 1
    assert read_rows(target)[0][0] == "ID_UNIQUE"


def test_trim_csv_rejects_an_empty_file(tmp_path):
    source = tmp_path / "in.csv"
    source.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        trim_csv(source, tmp_path / "out.csv")