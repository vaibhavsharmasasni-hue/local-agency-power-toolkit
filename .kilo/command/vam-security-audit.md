# VAM Security Audit Command

Runs a comprehensive security audit of the VAM codebase, checking for:
- RBAC enforcement on all routes
- Rate limiting configuration
- CSRF protection on mutating endpoints
- Security headers middleware
- Input validation and sanitization

## Usage

```
/kilo vam-security-audit
```

## Output

Returns a security audit report with pass/fail status for each check.