from tests.sample_cohorts import diabetes

FRONTEND = "http://localhost:3000"


def test_frontend_origin_may_call_the_api(client):
    response = client.post("/cohorts", json=diabetes(), headers={"Origin": FRONTEND})
    assert response.headers["access-control-allow-origin"] == FRONTEND


def test_preflight_of_a_json_post_is_answered(client):
    response = client.options(
        "/cohorts",
        headers={
            "Origin": FRONTEND,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == FRONTEND


def test_other_origins_get_no_cors_header(client):
    response = client.post("/cohorts", json=diabetes(), headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers
