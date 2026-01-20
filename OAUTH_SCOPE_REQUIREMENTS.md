# OAuth Scope Requirements for MCP Tools

This document lists the OAuth scopes required for each MCP tool to function properly. Some tools may be implemented but fail at runtime if the required scopes are not granted during OAuth connection.

## Gmail Tools

### Required Scopes

| Tool | Required Scope | Current Status | Notes |
|------|---------------|---------------|-------|
| `list_messages` | `gmail.readonly` | ✅ Working | Read-only access |
| `get_message` | `gmail.readonly` | ✅ Working | Read-only access |
| `search_emails` | `gmail.readonly` | ✅ Working | Read-only access |
| `get_labels` | `gmail.readonly` | ✅ Working | Read-only access |
| `send_email` | `gmail.send` | ✅ Working | Send email permission |
| `reply_to_email` | `gmail.send` | ✅ Working | Send email permission |
| `archive_email` | `gmail.modify` | ❌ **MISSING** | **Blocks tool functionality** |
| `modify_message` | `gmail.modify` | ❌ **MISSING** | **Blocks tool functionality** |

### Current Issue

**Problem**: `archive_email` and `modify_message` tools are implemented but return 403 errors.

**Error**:
```
403 Forbidden
"Request had insufficient authentication scopes"
"ACCESS_TOKEN_SCOPE_INSUFFICIENT"
Method: caribou.api.proto.MailboxService.ModifyMessage
```

**Root Cause**: Nango OAuth configuration for `google-mail` provider does not include the `gmail.modify` scope.

**Required Scope**: `https://www.googleapis.com/auth/gmail.modify`

**Solution**:
1. Update Nango provider configuration for `google-mail` to request `gmail.modify` scope
2. Users must disconnect and reconnect their Gmail account to grant new permissions
3. Once scope is granted, tools will work automatically

### Gmail API Scopes Reference

- `https://www.googleapis.com/auth/gmail.readonly` - Read-only access (messages, labels)
- `https://www.googleapis.com/auth/gmail.send` - Send emails and create drafts
- `https://www.googleapis.com/auth/gmail.modify` - Modify messages (archive, labels, read status)
- `https://www.googleapis.com/auth/gmail` - Full access (includes all above)

**Recommendation**: Use `gmail` scope for full functionality, or at minimum include `gmail.modify` for archive/modify operations.

---

## GitHub Tools

### Required Scopes

All GitHub tools require standard OAuth scopes. Most operations work with:
- `repo` - Full repository access (for private repos)
- `public_repo` - Public repository access only

**Current Status**: ✅ Working (assuming standard GitHub OAuth scopes are configured)

---

## Slack Tools

### Required Scopes

Slack tools require Bot Token Scopes:
- `channels:read` - List channels
- `channels:history` - Read channel messages
- `chat:write` - Send messages
- `users:read` - List users
- `channels:manage` - Invite users to channels (for `invite_user_to_channel`)

**Current Status**: ⚠️ Verify `channels:manage` scope is included for `invite_user_to_channel` tool

---

## Zoom Tools

### Required Scopes

Zoom tools require:
- `meeting:read` - List and get meetings
- `meeting:write` - Create meetings
- `recording:read` - Access recordings

**Current Status**: ✅ Working (assuming standard Zoom OAuth scopes)

---

## Action Items

### Immediate (Blocks Functionality)

1. **Gmail Modify Scope** (CRITICAL)
   - [ ] Update Nango `google-mail` provider configuration
   - [ ] Add `https://www.googleapis.com/auth/gmail.modify` scope
   - [ ] Document reconnection requirement for existing users
   - [ ] Test `archive_email` and `modify_message` after scope update

### Verification Needed

2. **Slack Channel Invite Scope**
   - [ ] Verify `channels:manage` scope is included in Nango Slack configuration
   - [ ] Test `invite_user_to_channel` tool

---

## Testing After Scope Updates

After updating OAuth scopes in Nango:

1. **Disconnect and reconnect** the affected service (Gmail, Slack, etc.)
2. **Run test files** to verify tools work:
   - `test_gmail_archive_modify.py` - Test Gmail modify operations
   - `test_slack_invite.py` - Test Slack invite operations
3. **Verify** no 403 errors occur
4. **Update documentation** once scopes are confirmed working

---

## Tool Response Format for Scope Issues

When a tool encounters a scope/permission issue, it now returns a structured response instead of just an error:

```json
{
  "success": false,
  "tool_available": true,
  "scope_issue": true,
  "message": "Tool is available but requires OAuth scope configuration...",
  "scope_needed": "https://www.googleapis.com/auth/gmail.modify",
  "action_required": "Reconnect Gmail account in Nango with gmail.modify scope",
  "would_succeed": true
}
```

This format allows agents to:
- Understand the tool is available and would work
- Know what scope is needed
- Guide users to fix the issue
- Continue with other operations

## Notes

- OAuth scopes are configured at the **Nango provider level**, not in the MCP server code
- Users must **reconnect** their accounts after scope changes to grant new permissions
- Some scopes may require **admin approval** in the OAuth provider (Google, Slack, etc.)
- Error messages from tools now include helpful guidance about missing scopes
- Tools return structured responses indicating scope issues rather than generic errors
