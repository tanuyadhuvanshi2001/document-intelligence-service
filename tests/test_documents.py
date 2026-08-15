def test_upload_document(client):
    resp = client.post("/documents", json={
        "title": "Test Report 1",
        "content": "Patient shows signs of diabetes and elevated blood pressure.",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert body["title"] == "Test Report 1"
    assert body["status"] == "processed"
    assert body["category"]  # auto-assigned by fallback categorizer
    assert body["ai_summary"]


def test_upload_empty_content_fails(client):
    resp = client.post("/documents", json={"title": "Empty", "content": "   "})
    assert resp.status_code == 422


def test_upload_duplicate_title_fails(client):
    client.post("/documents", json={"title": "Dup Title", "content": "some content here"})
    resp = client.post("/documents", json={"title": "Dup Title", "content": "different content"})
    assert resp.status_code == 409


def test_get_document(client):
    created = client.post("/documents", json={"title": "Get Me", "content": "content here"}).json()
    resp = client.get(f"/documents/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_get_nonexistent_document_returns_404(client):
    resp = client.get("/documents/does-not-exist")
    assert resp.status_code == 404


def test_update_document(client):
    created = client.post("/documents", json={"title": "Old Title", "content": "content"}).json()
    resp = client.put(f"/documents/{created['id']}", json={"title": "New Title"})
    assert resp.status_code == 200
    assert resp.json()["title"] == "New Title"


def test_delete_document(client):
    created = client.post("/documents", json={"title": "Delete Me", "content": "content"}).json()
    resp = client.delete(f"/documents/{created['id']}")
    assert resp.status_code == 204
    # should be gone now
    resp2 = client.get(f"/documents/{created['id']}")
    assert resp2.status_code == 404


def test_list_documents_pagination(client):
    for i in range(3):
        client.post("/documents", json={"title": f"Doc {i}", "content": f"content {i}"})

    resp = client.get("/documents?page=1&page_size=2")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 3
    assert len(body["items"]) == 2
