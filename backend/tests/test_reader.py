from app.importer.reader import read_csv


def test_rows_come_with_their_line_number_header_is_line_one(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"id,name\r\nP1,Ann\r\nP2,Bob\r\n")
    assert list(read_csv(path)) == [
        (2, {"id": "P1", "name": "Ann"}),
        (3, {"id": "P2", "name": "Bob"}),
    ]


def test_crlf_does_not_leak_into_the_last_column(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"id,name\r\nP1,Ann\r\n")
    ((_, row),) = read_csv(path)
    assert row["name"] == "Ann"


def test_quoted_comma_stays_in_one_field(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b'id,description\r\nP1,"Hyperlipidemia, unspecified"\r\n')
    ((_, row),) = read_csv(path)
    assert row["description"] == "Hyperlipidemia, unspecified"


def test_byte_order_mark_is_not_part_of_the_first_header(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"\xef\xbb\xbfid,name\nP1,Ann\n")
    ((_, row),) = read_csv(path)
    assert "id" in row


def test_empty_trailing_value_is_an_empty_string(tmp_path):
    path = tmp_path / "a.csv"
    path.write_bytes(b"id,death_date\r\nP1,\r\n")
    ((_, row),) = read_csv(path)
    assert row["death_date"] == ""
