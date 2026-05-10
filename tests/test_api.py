"""Test API endpoints."""

from fastapi.testclient import TestClient
import pytest


def test_health_check(test_client):
    """Test health check endpoint."""
    response = test_client.get("/health")
    assert response.status_code == 200
    assert "status" in response.json()


def test_root_endpoint(test_client):
    """Test root endpoint documentation."""
    response = test_client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert "endpoints" in data


def test_query_endpoint_missing_query(test_client):
    """Test query endpoint with missing query."""
    response = test_client.post("/query", json={})
    assert response.status_code == 400


# Placeholder for Phase 2 integration tests
def test_trace_retrieval_placeholder():
    """Placeholder for trace retrieval tests."""
    pass


def test_eval_summary_placeholder():
    """Placeholder for eval summary tests."""
    pass
