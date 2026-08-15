def test_search_returns_results(client):
    client.post("/documents", json={"title": "Diabetes Note", "content": "Patient has diabetes and high blood sugar."})
    client.post("/documents", json={"title": "Xray Note", "content": "Chest xray clear, no abnormality."})

    resp = client.post("/documents/search", json={"query": "diabetes blood sugar"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["query"] == "diabetes blood sugar"
    assert len(body["results"]) == 2
    for r in body["results"]:
        assert "similarity_score" in r
        assert "explanation" in r


def test_search_blank_query_returns_422(client):
    resp = client.post("/documents/search", json={"query": "   "})
    assert resp.status_code == 422


def test_related_documents(client):
    d1 = client.post("/documents", json={"title": "Doc One", "content": "diabetes and hypertension notes"}).json()
    client.post("/documents", json={"title": "Doc Two", "content": "diabetes lab results glucose"})

    resp = client.get(f"/documents/{d1['id']}/related")
    assert resp.status_code == 200
    body = resp.json()
    assert body["document_id"] == d1["id"]
    # source doc shouldn't show up in its own related list
    related_ids = [r["document_id"] for r in body["related"]]
    assert d1["id"] not in related_ids


def test_related_documents_404_for_missing_doc(client):
    resp = client.get("/documents/nonexistent/related")
    assert resp.status_code == 404


def test_health_endpoint(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["database"] == "up"
    assert body["vector_database"] == "up"
    assert "uptime_seconds" in body
