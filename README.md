# University Equipment Inventory, Reservation, and Borrowing Management System

A production-ready full-stack University Equipment Inventory, Reservation, and Borrowing Management System built with **Python**, **Django 5**, **Django REST Framework (DRF)**, **PostgreSQL**, and a clean, responsive web administration interface styled with **Bootstrap 5**, **Bootstrap Icons**, and **Chart.js** following modern Human-Computer Interaction (HCI) principles.

---

## 🏛️ System Architecture & App Modularization

The project is structured into 5 cohesive Django apps:

1. **`accounts`**:
   - Custom `User` model with 3 role tiers: **Administrator**, **Custodian**, and **Borrower**.
   - Django session authentication for the web administration interface.
   - Dual Token & JWT Authentication via `djangorestframework-simplejwt` and DRF TokenAuth for mobile apps.
   - Strict role-based permissions (`IsAdministratorUser`, `IsCustodianOrAdminUser`, `IsBorrowerUser`, `RoleRequiredMixin`, `@custodian_or_admin_required`).
   - `django-cors-headers` configured for Flutter mobile and cross-origin clients.

2. **`inventory`**:
   - `Equipment` model with `asset_code` (unique, indexed), `serial_number`, `name`, `category`, `item_type`, `location`, `condition` (`Good`, `Fair`, `Damaged`, `Under Maintenance`), `status` (`Available`, `Reserved`, `Borrowed`, `Deactivated`), and `is_active`.
   - Full CRUD, real-time search, multi-attribute filtering, and soft-deactivation toggle.
   - **Automated QR Code Generation**: Automatically creates a high-resolution, printable asset tag badge with QR code encoding `asset_code` using `qrcode` + `Pillow`.

3. **`reservations`**:
   - Reservation requests with `requested_start_date`, `requested_end_date`, `purpose`, and `status` (`Pending`, `Approved`, `Rejected`, `Cancelled`).
   - **Server-Side Conflict Prevention**: Built with database row-level locking (`transaction.atomic()` and `select_for_update()`) to prevent concurrent and overlapping reservations for the same equipment.
   - Custodian/Administrator approval and rejection workflow with mandatory `review_notes`.
   - Physical equipment release (`issued_at`, `expected_return_date`, `condition_on_release`) and returns (`returned_at`, `condition_on_return`).
   - Automatic equipment availability and condition updates upon return.
   - **Overdue Detection**: Automatically detects and flags items past `expected_return_date` as `Overdue` via background checks and `python manage.py check_overdue`.
   - **In-App Notification Records**: Real-time alerts for reservation submissions, approvals, rejections, release notices, return confirmations, and overdue reminders.

4. **`reports`**:
   - Responsive web dashboard showcasing:
     - Real-time inventory balances (Available, Reserved, Borrowed, Deactivated).
     - Fleet utilization rate KPI (`(Borrowed + Reserved) / Active * 100%`).
     - Interactive Chart.js graphs for Category and Physical Condition distribution.
     - Urgent Overdue items alert table with countdown/overdue badges.
     - Active borrowings tracking.
     - Full transaction audit history feed.
   - Downloadable CSV reports for Equipment Inventory and Borrowings log.

5. **`api`**:
   - RESTful endpoints for mobile (Flutter) and third-party integrations:
     - Authentication: `/api/auth/login/`, `/api/auth/logout/`, `/api/auth/profile/`, `/api/auth/jwt/`, `/api/auth/jwt/refresh/`
     - Equipment: `/api/equipment/`, `/api/equipment/<id>/`, `/api/equipment/lookup-qr/?code=...` (instant QR scan lookup)
     - Reservations: `/api/reservations/`, `/api/reservations/<id>/review/`, `/api/reservations/<id>/cancel/`
     - Issuance & Returns: `/api/borrowings/`, `/api/borrowings/issue/`, `/api/borrowings/<id>/return/`, `/api/borrowings/overdue/`
     - Notifications: `/api/notifications/`, `/api/notifications/read-all/`
     - Borrower Activity History: `/api/borrower/history/`
     - Dashboard Metrics: `/api/dashboard/stats/`
   - Interactive OpenAPI 3.0 documentation via **`drf-spectacular`**:
     - Swagger UI: `/api/docs/`
     - ReDoc: `/api/redoc/`
     - OpenAPI Schema: `/api/schema/`

---

## 🚀 Quick Start Guide

### 1. Prerequisites
- Python 3.10+
- PostgreSQL 14+ (Database: `equip_inventory_db`)

### 2. Environment Setup
The project uses a virtual environment `.venv`. To activate it:
```bash
# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# Windows Command Prompt
.\.venv\Scripts\activate.bat
```

Install requirements:
```bash
pip install -r requirements.txt
```

### 3. Database Configuration (`.env`)
Configure your PostgreSQL password in `.env`:
```ini
DB_NAME=equip_inventory_db
DB_USER=postgres
DB_PASSWORD=YOUR_POSTGRES_PASSWORD_HERE
DB_HOST=localhost
DB_PORT=5432
USE_SQLITE=False
```

> **Note:** If you want to run offline tests without a running PostgreSQL service, set `USE_SQLITE=True`.

### 4. Database Migrations & Initial Seed Data
Run the migrations and seed script:
```bash
python manage.py migrate
python manage.py seed_data
```

### 5. Start Development Server
```bash
python manage.py runserver 127.0.0.1:8000
```
Open your browser at: `http://127.0.0.1:8000/`

---

## 🔑 Default Seeded Accounts

The `seed_data` command creates ready-to-test accounts across all roles:

| Role | Username | Password | Access / Capabilities |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin` | `admin123` | Full administrative control, user management, reports, settings |
| **Custodian** | `custodian` | `custodian123` | Equipment registry, approval workflows, issue & return processing |
| **Borrower** | `john_doe` | `borrower123` | Browse catalog, book reservations, track borrowing history |
| **Borrower** | `jane_smith` | `borrower123` | Browse catalog, book reservations, track borrowing history |

---

## 🧪 Automated Testing

A comprehensive automated test suite (14 tests) covers models, server-side transactional conflict prevention, soft-deactivation, issuance/return lifecycles, role permissions, and DRF API endpoints:

```bash
python manage.py test
```

---

## 📱 Mobile App (Flutter) Integration

- **CORS Support**: `django-cors-headers` is configured with `CORS_ALLOW_ALL_ORIGINS = True` and loopback regex patterns (`10.0.2.2` for Android emulator).
- **Authentication**: Obtain tokens via `POST /api/auth/login/` or `POST /api/auth/jwt/`.
- **QR Code Scanning**: Mobile devices scanning an equipment barcode or QR code can immediately retrieve details via:
  ```http
  GET /api/equipment/lookup-qr/?code=UNIV-LAB-2026-001
  Headers:
    Authorization: Bearer <jwt_access_token>
  ```
