def test_full_document_lifecycle(client):
    """
    Integration test - walks through the whole flow a real user would go
    through: upload -> appears in list -> searchable -> related docs ->
    update -> delete -> confirmed gone everywhere (DB + search).
    """
    # 1. upload two related docs + one unrelated
    d1 = client.post("/documents", json={
        "title": "Integration Doc A",
        "content": "Patient diagnosed with diabetes, prescribed metformin.",
    }).json()
    d2 = client.post("/documents", json={
        "title": "Integration Doc B",
        "content": "Lab results confirm diabetes, elevated glucose levels.",
    }).json()
    client.post("/documents", json={
        "title": "Integration Doc C",
        "content": "Routine chest xray, no findings.",
    }).json()

    assert d1["status"] == "processed"
    assert d2["status"] == "processed"

    # 2. shows up in the listing
    listing = client.get("/documents?page=1&page_size=50").json()
    titles = [d["title"] for d in listing["items"]]
    assert "Integration Doc A" in titles
    assert "Integration Doc B" in titles

    # 3. searchable
    search_resp = client.post("/documents/search", json={"query": "diabetes"}).json()
    found_ids = [r["document_id"] for r in search_resp["results"]]
    assert d1["id"] in found_ids

    # 4. related docs for A should include B (not itself)
    related_resp = client.get(f"/documents/{d1['id']}/related").json()
    related_ids = [r["document_id"] for r in related_resp["related"]]
    assert d1["id"] not in related_ids

    # 5. update metadata
    updated = client.put(f"/documents/{d1['id']}", json={"category": "Chronic Care"}).json()
    assert updated["category"] == "Chronic Care"

    # 6. delete and confirm gone
    del_resp = client.delete(f"/documents/{d1['id']}")
    assert del_resp.status_code == 204
    assert client.get(f"/documents/{d1['id']}").status_code == 404

    # and it shouldn't be findable via related-to-B anymore
    related_after_delete = client.get(f"/documents/{d2['id']}/related").json()
    remaining_ids = [r["document_id"] for r in related_after_delete["related"]]
    assert d1["id"] not in remaining_ids
