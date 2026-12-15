# Acme Corp IT Security and VPN Policy

Effective Date: January 1, 2026
Policy Owner: IT Operations & Information Security

## Password and MFA Requirements
- All corporate accounts (Google Workspace, Okta SSO, GitHub, AWS) require passwords of at least **14 characters** managed through the company-approved password manager (1Password).
- **Hardware-backed Multi-Factor Authentication (MFA)** using an assigned YubiKey 5C NFC or phishing-resistant authenticator is mandatory for all employees. SMS-based OTP is prohibited.
- Passwords must never be shared in Slack, email, or support tickets.

## Corporate VPN Usage
- Employees must connect to the **Acme WireGuard Corporate VPN** whenever accessing internal engineering dashboards, staging environments, or HR systems from outside the office network.
- Connecting to corporate resources over unencrypted public Wi-Fi (airports, cafes, hotels) without the VPN active is strictly prohibited.
- If your VPN certificate expires or fails to connect, open a **High-priority IT ticket** immediately.

## Device Security and Lock Policy
- Company laptops must have full-disk encryption (FileVault on macOS, BitLocker on Windows) enabled at all times.
- Automatic screen lock must be configured for **5 minutes or less** of inactivity.
- Unauthorized USB storage devices are blocked by endpoint protection; request an exception via an IT Security ticket if needed for client deliverables.

## Phishing and Incident Reporting
Suspected phishing emails, credential leaks, or suspicious login alerts must be reported within **1 hour** by forwarding the message to `security@acme.example` or opening an Urgent IT ticket.
