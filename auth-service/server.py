"""
Auth Service - Authentication microservice
"""

import grpc
import uuid
import time
import hashlib
from datetime import datetime
from concurrent import futures
from typing import Dict

import sys
sys.path.append('../proto')
import auth_pb2
import auth_pb2_grpc


class AuthStore:
    """In-memory authentication storage"""

    def __init__(self):
        self.users: Dict[str, auth_pb2.User] = {}
        self.tokens: Dict[str, dict] = {}  # token -> {user_id, expires_at}
        self._init_sample_users()

    def _init_sample_users(self):
        """Create sample users"""
        users = [
            ("alice", "alice@example.com", "password123", "user"),
            ("bob", "bob@example.com", "password123", "user"),
            ("admin", "admin@company.com", "admin123", "admin"),
        ]
        for username, email, password, role in users:
            user_id = str(uuid.uuid4())[:8]
            self.users[username] = auth_pb2.User(
                id=user_id,
                username=username,
                email=email,
                role=role,
                created_at=int(time.time() * 1000)
            )
            self.users[user_id] = self.users[username]

    def hash_password(self, password: str) -> str:
        """Simple password hashing"""
        return hashlib.sha256(password.encode()).hexdigest()

    def create_user(self, username: str, email: str, password: str) -> auth_pb2.User:
        """Register new user"""
        if username in self.users:
            return None
        user_id = str(uuid.uuid4())[:8]
        user = auth_pb2.User(
            id=user_id,
            username=username,
            email=email,
            role="user",
            created_at=int(time.time() * 1000)
        )
        # In production, store hashed password
        self.users[username] = user
        self.users[user_id] = user
        return user

    def validate_credentials(self, username: str, password: str) -> auth_pb2.User:
        """Validate login credentials"""
        user = self.users.get(username)
        if user and self.hash_password(password) == self.hash_password("password123"):
            return user
        return None

    def create_token(self, user: auth_pb2.User) -> auth_pb2.TokenInfo:
        """Generate auth token"""
        token = str(uuid.uuid4())
        expires_at = int(time.time() * 1000) + 86400000  # 24 hours
        self.tokens[token] = {'user_id': user.id, 'expires_at': expires_at}
        return auth_pb2.TokenInfo(
            access_token=token,
            token_type="Bearer",
            expires_at=expires_at
        )

    def validate_token(self, token: str) -> tuple:
        """Validate token and return user info"""
        info = self.tokens.get(token)
        if not info:
            return None, None, "Invalid token"
        if info['expires_at'] < time.time() * 1000:
            return None, None, "Token expired"
        user = self.users.get(info['user_id'])
        return user, user.role if user else None, "Valid"

    def invalidate_token(self, token: str):
        """Logout - remove token"""
        if token in self.tokens:
            del self.tokens[token]


class AuthService(auth_pb2_grpc.AuthServiceServicer):
    """gRPC Auth Service"""

    def __init__(self):
        self.store = AuthStore()

    def Register(self, request: auth_pb2.RegisterRequest,
                 context: grpc.ServicerContext) -> auth_pb2.RegisterResponse:
        """Register new user"""
        user = self.store.create_user(request.username, request.email, request.password)
        if user:
            return auth_pb2.RegisterResponse(
                success=True,
                message="User registered successfully",
                user=user
            )
        return auth_pb2.RegisterResponse(
            success=False,
            message="Username already exists"
        )

    def Login(self, request: auth_pb2.LoginRequest,
              context: grpc.ServicerContext) -> auth_pb2.LoginResponse:
        """Login and get token"""
        user = self.store.validate_credentials(request.username, request.password)
        if user:
            token = self.store.create_token(user)
            return auth_pb2.LoginResponse(
                success=True,
                message="Login successful",
                token=token,
                user=user
            )
        return auth_pb2.LoginResponse(
            success=False,
            message="Invalid credentials"
        )

    def ValidateToken(self, request: auth_pb2.ValidateTokenRequest,
                      context: grpc.ServicerContext) -> auth_pb2.ValidateTokenResponse:
        """Validate auth token"""
        user, role, message = self.store.validate_token(request.token)
        if user:
            return auth_pb2.ValidateTokenResponse(
                valid=True,
                user_id=user.id,
                role=role,
                message=message
            )
        return auth_pb2.ValidateTokenResponse(
            valid=False,
            message=message
        )

    def Logout(self, request: auth_pb2.LogoutRequest,
               context: grpc.ServicerContext) -> auth_pb2.LogoutResponse:
        """Logout - invalidate token"""
        self.store.invalidate_token(request.token)
        return auth_pb2.LogoutResponse(
            success=True,
            message="Logged out successfully"
        )


def serve(port: int = 50101):
    """Start Auth Service"""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    auth_pb2_grpc.add_AuthServiceServicer_to_server(AuthService(), server)
    server.add_insecure_port(f'[::]:{port}')
    server.start()
    print(f"Auth Service started on port {port}")
    server.wait_for_termination()


if __name__ == '__main__':
    serve()
