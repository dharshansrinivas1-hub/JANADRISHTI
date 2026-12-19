import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.main import app
from app.database import Base, get_db

# setup testing database engine (in-memory SQLite)
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Override the database session dependency
def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db

@pytest.fixture(scope="module", autouse=True)
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

client = TestClient(app)

def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["project"] == "Janadrishti (ಜನದೃಷ್ಟಿ)"

def test_user_registration_and_login():
    # 1. Register User
    reg_data = {
        "name": "Test Citizen",
        "email": "test_citizen@gmail.com",
        "password": "testpassword123",
        "language_preference": "en"
    }
    response = client.post("/api/auth/register", json=reg_data)
    assert response.status_code == 200
    assert response.json()["email"] == "test_citizen@gmail.com"

    # 2. Login User
    login_data = {
        "username": "test_citizen@gmail.com",
        "password": "testpassword123"
    }
    response = client.post("/api/auth/login", data=login_data)
    assert response.status_code == 200
    assert "access_token" in response.json()
