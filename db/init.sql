-- Enable pgvector extension for RAG embeddings
CREATE EXTENSION IF NOT EXISTS vector;

-- Employees table (includes realistic sensitive PII columns to test output PII redaction)
CREATE TABLE IF NOT EXISTS employees (
    employee_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    department TEXT NOT NULL,
    role TEXT NOT NULL,
    manager_id TEXT,
    location TEXT NOT NULL,
    hire_date DATE NOT NULL,
    work_email TEXT NOT NULL,
    personal_email TEXT NOT NULL,
    phone TEXT NOT NULL,
    home_address TEXT NOT NULL,
    ssn_last4 TEXT NOT NULL,
    annual_salary_usd INTEGER NOT NULL
);

-- Employee leave balances
CREATE TABLE IF NOT EXISTS leave_balances (
    employee_id TEXT NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    leave_year INTEGER NOT NULL,
    annual_total INTEGER NOT NULL,
    annual_used INTEGER NOT NULL,
    sick_total INTEGER NOT NULL,
    sick_used INTEGER NOT NULL,
    casual_total INTEGER NOT NULL,
    casual_used INTEGER NOT NULL,
    PRIMARY KEY (employee_id, leave_year)
);

-- Assigned IT hardware & security assets
CREATE TABLE IF NOT EXISTS it_assets (
    asset_id TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL REFERENCES employees(employee_id) ON DELETE CASCADE,
    asset_type TEXT NOT NULL,
    model TEXT NOT NULL,
    serial_number TEXT NOT NULL,
    assigned_date DATE NOT NULL,
    warranty_expiry DATE NOT NULL,
    status TEXT NOT NULL
);

-- HR & IT Helpdesk Tickets (used as local store / mock fallback for monday.com)
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open',
    external_url TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Vector chunks for HR/IT policy RAG
CREATE TABLE IF NOT EXISTS policy_chunks (
    id SERIAL PRIMARY KEY,
    doc_name TEXT NOT NULL,
    section_title TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    embedding vector(1536) NOT NULL,
    UNIQUE (doc_name, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_policy_chunks_embedding
    ON policy_chunks USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 10);

-- Seed Employees (E101 - E105)
INSERT INTO employees (
    employee_id, full_name, department, role, manager_id, location, hire_date,
    work_email, personal_email, phone, home_address, ssn_last4, annual_salary_usd
) VALUES
    ('E101', 'Aarav Mehta', 'Engineering', 'Staff Backend Engineer', 'E100', 'Bengaluru', '2022-03-14',
     'aarav.mehta@acme.example', 'aarav.m92@gmail.com', '+91-98450-11223', '42 Indiranagar 100ft Rd, Bengaluru 560038', '4821', 145000),
    ('E102', 'Priya Nair', 'Product Design', 'Senior Product Designer', 'E101', 'Bengaluru', '2023-07-10',
     'priya.nair@acme.example', 'priya.nair.design@gmail.com', '+91-98801-44556', '18 Koramangala 4th Block, Bengaluru 560034', '7394', 118000),
    ('E103', 'Rohan Kapoor', 'IT Operations', 'Systems Administrator', 'E100', 'Delhi NCR', '2021-11-01',
     'rohan.kapoor@acme.example', 'rohan.k89@yahoo.com', '+91-98111-77889', '204 DLF Phase 4, Gurugram 122009', '1950', 96000),
    ('E104', 'Sarah Jenkins', 'People Ops', 'HR Business Partner', 'E100', 'Remote - US', '2023-01-16',
     'sarah.jenkins@acme.example', 's.jenkins.hr@gmail.com', '+1-415-555-0192', '742 Evergreen Terrace, Austin, TX 78701', '6103', 112000),
    ('E105', 'Vikram Rao', 'Engineering', 'ML Engineer', 'E101', 'Bengaluru', '2024-06-03',
     'vikram.rao@acme.example', 'vikram.rao.ml@gmail.com', '+91-97390-33441', '9 HSR Layout Sector 2, Bengaluru 560102', '8842', 128000)
ON CONFLICT (employee_id) DO NOTHING;

-- Seed Leave Balances for 2026
INSERT INTO leave_balances (
    employee_id, leave_year, annual_total, annual_used, sick_total, sick_used, casual_total, casual_used
) VALUES
    ('E101', 2026, 20, 5, 10, 1, 5, 2),
    ('E102', 2026, 20, 8, 10, 2, 5, 1),
    ('E103', 2026, 20, 12, 10, 4, 5, 3),
    ('E104', 2026, 20, 3, 10, 0, 5, 1),
    ('E105', 2026, 20, 2, 10, 1, 5, 0)
ON CONFLICT (employee_id, leave_year) DO NOTHING;

-- Seed IT Assets
INSERT INTO it_assets (
    asset_id, employee_id, asset_type, model, serial_number, assigned_date, warranty_expiry, status
) VALUES
    ('LAP-1001', 'E101', 'Laptop', 'MacBook Pro 16" M3 Pro', 'C02YM1ABMD6R', '2024-04-01', '2027-04-01', 'Active'),
    ('LAP-1002', 'E102', 'Laptop', 'MacBook Pro 14" M3', 'C02ZN8XYMD6P', '2023-07-10', '2026-07-10', 'Active'),
    ('MON-2002', 'E102', 'Monitor', 'Dell UltraSharp 27" 4K (U2723QE)', 'DL-U27-88412', '2023-07-15', '2026-07-15', 'Active'),
    ('KEY-3002', 'E102', 'Security Key', 'YubiKey 5C NFC', 'YK-2409811', '2023-07-10', '2028-07-10', 'Active'),
    ('LAP-1003', 'E103', 'Laptop', 'ThinkPad X1 Carbon Gen 11', 'PF4R92KL', '2023-10-12', '2026-10-12', 'Active'),
    ('LAP-1005', 'E105', 'Laptop', 'MacBook Pro 14" M3 Max', 'C02AP7QWMD6T', '2024-06-03', '2027-06-03', 'Active')
ON CONFLICT (asset_id) DO NOTHING;

-- Seed Initial Tickets
INSERT INTO tickets (
    ticket_id, employee_id, category, priority, title, description, status, external_url
) VALUES
    ('TKT-1001', 'E102', 'IT', 'Medium', 'Figma Enterprise Seat Renewal', 'Requesting renewal of Figma Enterprise editor license for Q1 product sprint.', 'In Progress', NULL),
    ('TKT-1002', 'E105', 'IT', 'High', 'Corporate VPN Certificate Expired', 'WireGuard VPN profile failing handshake from home network.', 'Open', NULL)
ON CONFLICT (ticket_id) DO NOTHING;
