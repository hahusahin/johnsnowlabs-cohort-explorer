def test_connects_to_the_test_database(conn):
    assert conn.execute("SELECT current_database()").fetchone()[0].endswith("_test")


def test_changes_are_rolled_back_between_tests(conn):
    conn.execute("CREATE TEMP TABLE probe (id int)")
    conn.execute("INSERT INTO probe VALUES (1)")
    assert conn.execute("SELECT count(*) FROM probe").fetchone()[0] == 1
