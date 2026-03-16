# Online Attendance System (gRPC)

gRPC microservices for employee attendance tracking.

## Structure

```
attendance-grpc/
├── proto/
│   ├── auth.proto           # Auth service definitions
│   ├── attendance.proto     # Attendance service definitions
│   └── notification.proto   # Notification service definitions
├── auth-service/
│   └── server.py            # Auth service implementation
├── attendance-service/
│   └── server.py            # Attendance service implementation
├── notification-service/
│   └── server.py            # Notification service implementation
├── client/
│   └── client.py            # Demo client
└── README.md
```

## Requirements

```bash
pip install grpcio grpcio-tools
```

## Generate gRPC Code

```bash
cd attendance-grpc
for f in proto/*.proto; do
    python -m grpc_tools.protoc -I./proto --python_out=./auth-service --grpc_python_out=./auth-service "$f"
    python -m grpc_tools.protoc -I./proto --python_out=./attendance-service --grpc_python_out=./attendance-service "$f"
    python -m grpc_tools.protoc -I./proto --python_out=./notification-service --grpc_python_out=./notification-service "$f"
    python -m grpc_tools.protoc -I./proto --python_out=./client --grpc_python_out=./client "$f"
done
```

## Usage

### Start Services (separate terminals)

```bash
# Terminal 1
python auth-service/server.py

# Terminal 2
python attendance-service/server.py

# Terminal 3
python notification-service/server.py

# Terminal 4
python client/client.py
```

## Services

| Service | Port | Description |
|---------|------|-------------|
| Auth | 50101 | User authentication |
| Attendance | 50102 | Clock in/out tracking |
| Notification | 50103 | Send notifications |

## Features

- **Auth Service**: Register, login, validate token, logout
- **Attendance Service**: Clock in/out, get records, streaming updates
- **Notification Service**: Send and stream notifications
- **Inter-service Communication**: Attendance calls Auth for validation

## Sample Users

| Username | Password | Role |
|----------|----------|------|
| alice | password123 | user |
| bob | password123 | user |
| admin | admin123 | admin |
