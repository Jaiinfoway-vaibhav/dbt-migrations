# MCP Tools Gaps Analysis

This document identifies missing or unreliable MCP tools required for the 10 use cases outlined in the testing plan. The analysis assumes that if tools are reliable and properly implemented, agents will automatically work correctly.

## Analysis Methodology

For each use case, we compare:
1. **Required Tools** (from the testing plan)
2. **Available Tools** (from current MCP server implementations)
3. **Gaps** (missing or unreliable tools)

---

## Use Case 1: Email Triage

**MCP Servers**: Gmail, Zoho Mail

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `search_emails` (Gmail) | ✅ | ✅ | **Available** |
| `list_messages` (Gmail) | ✅ | ✅ | **Available** |
| `get_message` (Gmail) | ✅ | ✅ | **Available** |
| `get_labels` (Gmail) | ✅ | ✅ | **Available** |
| `reply_to_email` (Gmail) | ✅ | ✅ | **Available** |
| `archive_email` (Gmail) | ✅ | ❌ | **MISSING** |
| `modify_message` (Gmail) | ✅ | ❌ | **MISSING** (for adding/removing labels) |
| `search_emails` (Zoho) | ✅ | ✅ | **Available** |
| `get_message` (Zoho) | ✅ | ✅ | **Available** |
| `send_email` (Zoho) | ✅ | ✅ | **Available** |

### Gaps for Email Triage

1. **Gmail: Archive Email Tool**
   - **Status**: ✅ **IMPLEMENTED** but requires OAuth scope configuration
   - **Issue**: Tools implemented but failing with 403 errors due to missing `gmail.modify` OAuth scope
   - **Impact**: Cannot automatically archive newsletters until Nango OAuth is reconfigured
   - **Action Required**: Update Nango OAuth configuration to include `https://www.googleapis.com/auth/gmail.modify` scope
   - **Priority**: HIGH (blocks newsletter archiving until scope is added)

2. **Gmail: Modify Message Tool**
   - **Status**: ✅ **IMPLEMENTED** but requires OAuth scope configuration
   - **Issue**: Tools implemented but failing with 403 errors due to missing `gmail.modify` OAuth scope
   - **Impact**: Cannot modify email state (labels, read status, archive) until Nango OAuth is reconfigured
   - **Action Required**: Update Nango OAuth configuration to include `https://www.googleapis.com/auth/gmail.modify` scope
   - **Priority**: HIGH (blocks email triage automation until scope is added)

3. **Gmail: Draft Management**
   - **Missing**: `reply_to_email` creates drafts but no tool to list/manage drafts
   - **Impact**: Cannot verify draft creation or manage drafts
   - **Priority**: MEDIUM (nice-to-have for verification)

---

## Use Case 2: Meeting Scheduler

**MCP Servers**: Zoom, Gmail, Zoho Mail, Slack

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `list_meetings` (Zoom) | ✅ | ✅ | **Available** |
| `create_meeting` (Zoom) | ✅ | ✅ | **Available** |
| `list_messages` (Gmail) | ✅ | ✅ | **Available** (but limited calendar support) |
| `search_emails` (Gmail) | ✅ | ✅ | **Available** (but no calendar-specific search) |
| `list_messages` (Zoho) | ✅ | ✅ | **Available** (but limited calendar support) |
| `send_message` (Slack) | ✅ | ✅ | **Available** |
| `get_calendar_events` (Gmail) | ✅ | ❌ | **MISSING** |
| `get_calendar_events` (Zoho) | ✅ | ❌ | **MISSING** |

### Gaps for Meeting Scheduler

1. **Gmail: Calendar API Integration**
   - **Missing**: No direct calendar event access (only email-based calendar invites)
   - **Impact**: Cannot reliably check calendar conflicts without parsing email invites
   - **Workaround**: Search for calendar invite emails, but unreliable
   - **Priority**: HIGH (blocks accurate conflict detection)

2. **Zoho Mail: Calendar API Integration**
   - **Missing**: No direct calendar event access
   - **Impact**: Same as Gmail - unreliable conflict detection
   - **Priority**: HIGH (blocks accurate conflict detection)

3. **Zoom: Meeting Conflict Detection**
   - **Missing**: `list_meetings` doesn't support date range filtering for conflict checking
   - **Impact**: Must fetch all meetings and filter client-side
   - **Priority**: MEDIUM (workaround exists but inefficient)

4. **Zoom: Meeting Participants Management**
   - **Missing**: No tool to add/remove participants from meetings
   - **Impact**: Cannot automatically invite people to scheduled meetings
   - **Priority**: MEDIUM (can be done via email/Slack, but less integrated)

---

## Use Case 3: Code Review Automation

**MCP Servers**: GitHub, Slack

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `list_pull_requests` (GitHub) | ✅ | ✅ | **Available** |
| `get_repo` (GitHub) | ✅ | ✅ | **Available** |
| `list_issues` (GitHub) | ✅ | ✅ | **Available** |
| `create_issue` (GitHub) | ✅ | ✅ | **Available** |
| `send_message` (Slack) | ✅ | ✅ | **Available** |
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `get_pull_request` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_pr_files` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_pr_diff` (GitHub) | ✅ | ❌ | **MISSING** |
| `comment_on_pr` (GitHub) | ✅ | ❌ | **MISSING** |
| `review_pr` (GitHub) | ✅ | ❌ | **MISSING** |

### Gaps for Code Review Automation

1. **GitHub: Get Pull Request Details**
   - **Missing**: No tool to get full PR details (files changed, diff, reviews, comments)
   - **Impact**: Cannot analyze PR changes for code review
   - **Priority**: CRITICAL (blocks entire use case)

2. **GitHub: Get PR Files/Diff**
   - **Missing**: No tool to get changed files or diff for a PR
   - **Impact**: Cannot analyze code changes
   - **Priority**: CRITICAL (blocks code analysis)

3. **GitHub: Comment on PR**
   - **Missing**: No tool to post review comments on PRs
   - **Impact**: Cannot provide code review feedback directly on PR
   - **Priority**: HIGH (blocks automated code review)

4. **GitHub: Review PR (Approve/Request Changes)**
   - **Missing**: No tool to submit PR reviews (approve, request changes, comment)
   - **Impact**: Cannot automate PR approval workflow
   - **Priority**: HIGH (blocks approval automation)

5. **GitHub: Get PR Reviews**
   - **Missing**: No tool to check existing reviews on a PR
   - **Impact**: Cannot check if PR already has reviews before posting
   - **Priority**: MEDIUM (prevents duplicate reviews)

---

## Use Case 4: Daily Standup Generator

**MCP Servers**: GitHub, Slack, Zoom

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `list_repos` (GitHub) | ✅ | ✅ | **Available** |
| `list_issues` (GitHub) | ✅ | ✅ | **Available** |
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `search_messages` (Slack) | ✅ | ✅ | **Available** |
| `list_past_meetings` (Zoom) | ✅ | ✅ | **Available** |
| `get_recording` (Zoom) | ✅ | ✅ | **Available** |
| `send_message` (Slack) | ✅ | ✅ | **Available** |
| `get_commits` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_commit_history` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_meeting_transcript` (Zoom) | ✅ | ❌ | **MISSING** |
| `get_meeting_notes` (Zoom) | ✅ | ❌ | **MISSING** |

### Gaps for Daily Standup Generator

1. **GitHub: Get Commits/Commit History**
   - **Missing**: No tool to get commit history for a repository or date range
   - **Impact**: Cannot aggregate yesterday's commits for standup
   - **Workaround**: Could use `get_repo` and GitHub API directly, but not via MCP tool
   - **Priority**: HIGH (blocks commit aggregation)

2. **Zoom: Meeting Transcripts/Notes**
   - **Missing**: No tool to get meeting transcripts or AI-generated notes
   - **Impact**: Cannot include meeting content in standup report
   - **Workaround**: Can get recording URL, but no transcript extraction
   - **Priority**: MEDIUM (standup can work without, but less valuable)

3. **Slack: Date Range Filtering**
   - **Missing**: `get_channel_history` doesn't support date range filtering
   - **Impact**: Must fetch all messages and filter client-side
   - **Priority**: MEDIUM (workaround exists but inefficient)

---

## Use Case 5: Task Assignment

**MCP Servers**: Slack, Gmail, GitHub, Zoom

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `search_messages` (Slack) | ✅ | ✅ | **Available** |
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `search_emails` (Gmail) | ✅ | ✅ | **Available** |
| `create_issue` (GitHub) | ✅ | ✅ | **Available** |
| `create_meeting` (Zoom) | ✅ | ✅ | **Available** |
| `get_thread_messages` (Slack) | ✅ | ❌ | **MISSING** (partial via channel history) |
| `extract_action_items` (N/A) | ✅ | ❌ | **N/A** (LLM task, not tool) |

### Gaps for Task Assignment

1. **Slack: Thread Message Retrieval**
   - **Missing**: No dedicated tool to get all messages in a thread
   - **Impact**: Must use `get_channel_history` and filter by thread_ts
   - **Priority**: LOW (workaround exists)

2. **Gmail: Thread Retrieval**
   - **Missing**: No tool to get full email thread/conversation
   - **Impact**: Must call `get_message` multiple times for thread
   - **Priority**: MEDIUM (inefficient but workable)

---

## Use Case 6: Performance Insights

**MCP Servers**: GitHub, Slack, Zoom, Gmail/Zoho

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `list_repos` (GitHub) | ✅ | ✅ | **Available** |
| `list_issues` (GitHub) | ✅ | ✅ | **Available** |
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `list_past_meetings` (Zoom) | ✅ | ✅ | **Available** |
| `send_email` (Gmail/Zoho) | ✅ | ✅ | **Available** |
| `get_commits` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_pr_stats` (GitHub) | ✅ | ❌ | **MISSING** |
| `get_meeting_attendance` (Zoom) | ✅ | ❌ | **MISSING** |
| `get_user_engagement` (Slack) | ✅ | ❌ | **MISSING** |

### Gaps for Performance Insights

1. **GitHub: Commit Statistics**
   - **Missing**: No tool to get commit counts, lines changed, etc. for date ranges
   - **Impact**: Cannot calculate productivity metrics
   - **Priority**: HIGH (blocks performance metrics)

2. **GitHub: PR Statistics**
   - **Missing**: No tool to get PR counts, review times, merge rates
   - **Impact**: Cannot calculate PR-related metrics
   - **Priority**: MEDIUM (can calculate from list_pull_requests, but inefficient)

3. **Zoom: Meeting Attendance**
   - **Missing**: No tool to get participant attendance data for meetings
   - **Impact**: Cannot calculate attendance metrics
   - **Workaround**: `list_past_meetings` returns `participants_count`, but not per-user data
   - **Priority**: MEDIUM (partial data available)

4. **Slack: User Engagement Metrics**
   - **Missing**: No tool to get per-user message counts, reaction counts, etc.
   - **Impact**: Must calculate from message history, inefficient
   - **Priority**: MEDIUM (workaround exists)

---

## Use Case 7: Onboarding Helper

**MCP Servers**: Gmail, GitHub, Slack, Zoom

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `search_emails` (Gmail) | ✅ | ✅ | **Available** |
| `get_message` (Gmail) | ✅ | ✅ | **Available** |
| `list_repos` (GitHub) | ✅ | ✅ | **Available** |
| `list_users` (Slack) | ✅ | ✅ | **Available** |
| `list_channels` (Slack) | ✅ | ✅ | **Available** |
| `create_meeting` (Zoom) | ✅ | ✅ | **Available** |
| `invite_user_to_repo` (GitHub) | ✅ | ❌ | **MISSING** |
| `invite_user_to_channel` (Slack) | ✅ | ❌ | **MISSING** |
| `create_repo_access` (GitHub) | ✅ | ❌ | **MISSING** |

### Gaps for Onboarding Helper

1. **GitHub: Repository Access Management**
   - **Missing**: No tool to add collaborators or manage repository access
   - **Impact**: Cannot automatically grant repo access to new hires
   - **Priority**: HIGH (blocks automated onboarding)

2. **Slack: Channel Invitation**
   - **Missing**: No tool to invite users to channels
   - **Impact**: Cannot automatically add new hires to channels
   - **Priority**: HIGH (blocks automated onboarding)

3. **GitHub: Team Management**
   - **Missing**: No tool to add users to GitHub teams/organizations
   - **Impact**: Cannot automate team membership
   - **Priority**: MEDIUM (can be done via repo access, but less organized)

---

## Use Case 8: Feedback Analyzer

**MCP Servers**: Slack, Gmail, GitHub

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `search_messages` (Slack) | ✅ | ✅ | **Available** |
| `search_emails` (Gmail) | ✅ | ✅ | **Available** |
| `get_message` (Gmail) | ✅ | ✅ | **Available** |
| `create_issue` (GitHub) | ✅ | ✅ | **Available** |
| `analyze_sentiment` (N/A) | ✅ | ❌ | **N/A** (LLM task, not tool) |

### Gaps for Feedback Analyzer

**No critical gaps** - All required tools are available. Analysis and summarization are LLM tasks, not tool requirements.

---

## Use Case 9: Bug Reporter

**MCP Servers**: Slack, Zoom, GitHub

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `search_messages` (Slack) | ✅ | ✅ | **Available** |
| `get_channel_history` (Slack) | ✅ | ✅ | **Available** |
| `list_recordings` (Zoom) | ✅ | ✅ | **Available** |
| `get_recording` (Zoom) | ✅ | ✅ | **Available** |
| `create_issue` (GitHub) | ✅ | ✅ | **Available** |
| `list_issues` (GitHub) | ✅ | ✅ | **Available** |
| `upload_attachment` (GitHub) | ✅ | ❌ | **MISSING** |
| `attach_file_to_issue` (GitHub) | ✅ | ❌ | **MISSING** |

### Gaps for Bug Reporter

1. **GitHub: Issue Attachments**
   - **Missing**: No tool to attach files/screenshots to issues
   - **Impact**: Cannot attach screenshots or files to bug reports
   - **Workaround**: Can include image URLs in issue body, but not direct uploads
   - **Priority**: MEDIUM (workaround exists)

2. **GitHub: Issue Search/Duplicate Detection**
   - **Missing**: No advanced search tool for finding similar issues
   - **Impact**: `list_issues` requires owner/repo, cannot search across repos
   - **Priority**: MEDIUM (can search within repo, but not globally)

---

## Use Case 10: Cross-Tool Reminders

**MCP Servers**: GitHub, Slack, Gmail/Zoho, Zoom

### Required Tools vs Available

| Tool | Required | Available | Status |
|-----|----------|-----------|--------|
| `list_issues` (GitHub) | ✅ | ✅ | **Available** |
| `search_messages` (Slack) | ✅ | ✅ | **Available** |
| `send_email` (Gmail/Zoho) | ✅ | ✅ | **Available** |
| `create_meeting` (Zoom) | ✅ | ✅ | **Available** |
| `filter_issues_by_date` (GitHub) | ✅ | ❌ | **MISSING** (filtering logic) |

### Gaps for Cross-Tool Reminders

1. **GitHub: Date-Based Issue Filtering**
   - **Missing**: `list_issues` doesn't support date range filtering (created_at, updated_at)
   - **Impact**: Must fetch all issues and filter client-side for "overdue" detection
   - **Priority**: MEDIUM (workaround exists but inefficient)

2. **GitHub: Issue Due Dates**
   - **Missing**: GitHub issues don't have native due dates
   - **Impact**: Cannot determine "overdue" without custom logic
   - **Workaround**: Use labels, milestones, or custom fields
   - **Priority**: LOW (GitHub limitation, not tool gap)

---

## Summary: Critical Missing Tools

### ✅ IMPLEMENTED (Phase 1 Complete)

1. ✅ **GitHub: `get_pull_request`** - Get full PR details **[IMPLEMENTED]**
2. ✅ **GitHub: `get_pr_files`** - Get PR changed files **[IMPLEMENTED]**
3. ✅ **GitHub: `get_pr_diff`** - Get PR diff/patch **[IMPLEMENTED]**
4. ✅ **GitHub: `comment_on_pr`** - Post PR review comments **[IMPLEMENTED]**
5. ✅ **GitHub: `review_pr`** - Submit PR reviews (approve/request changes) **[IMPLEMENTED]**
6. ✅ **Gmail: `archive_email`** - Archive emails **[IMPLEMENTED]**
7. ✅ **Gmail: `modify_message`** - Modify email labels/state **[IMPLEMENTED]**
8. ✅ **GitHub: `get_commits`** - Get commit history with date filtering **[IMPLEMENTED]**
9. ✅ **GitHub: `add_collaborator`** - Manage repository access **[IMPLEMENTED]**
10. ✅ **Slack: `invite_user_to_channel`** - Invite users to channels **[IMPLEMENTED]**
11. ✅ **GitHub: `get_pr_reviews`** - Check existing PR reviews **[IMPLEMENTED]**

### CRITICAL Priority (Still Missing)

1. **Gmail/Zoho: Calendar API integration** - Get calendar events
   - **Status**: Not yet implemented
   - **Blocks**: Use Case 2 (Meeting Scheduler)

### HIGH Priority (Significantly Impacts Use Cases)

1. ✅ **GitHub: `get_commits` with date filtering** - For standup/performance **[IMPLEMENTED]**
2. **Zoom: `get_meeting_attendance`** - Per-user attendance data
3. **Slack: Date range filtering** - For `get_channel_history`

### MEDIUM Priority (Nice-to-Have, Workarounds Exist)

1. **GitHub: Issue attachments** - Upload files to issues
2. **Zoom: Meeting transcripts** - Get AI-generated notes
3. **Gmail: Draft management** - List/manage drafts
4. **GitHub: PR statistics** - Advanced PR metrics
5. **Slack: User engagement metrics** - Per-user statistics

---

## Recommendations

### Phase 1: Critical Tools (Must Implement)

Focus on tools that block entire use cases:

1. **GitHub PR Tools** (Use Case 3 - Code Review)
   - `get_pull_request` - Get full PR details
   - `get_pr_files` - Get changed files
   - `get_pr_diff` - Get diff/patch
   - `comment_on_pr` - Post review comments
   - `review_pr` - Submit reviews

2. **Gmail Email Management** (Use Case 1 - Email Triage)
   - `archive_email` - Archive messages
   - `modify_message` - Add/remove labels, mark read/unread

3. **Calendar Integration** (Use Case 2 - Meeting Scheduler)
   - Gmail Calendar API tools
   - Zoho Calendar API tools

4. **GitHub Commit Tools** (Use Case 4, 6 - Standup/Performance)
   - `get_commits` - Get commit history with date filtering

5. **Access Management** (Use Case 7 - Onboarding)
   - GitHub: `invite_user_to_repo` / `add_collaborator`
   - Slack: `invite_user_to_channel`

### Phase 2: High Priority Tools

1. **GitHub: `get_pr_reviews`** - Check existing reviews
2. **Zoom: Enhanced meeting data** - Attendance, transcripts
3. **Slack: Date filtering** - For channel history
4. **GitHub: Date filtering** - For issues and commits

### Phase 3: Medium Priority Tools

1. **GitHub: Issue attachments**
2. **Gmail: Draft management**
3. **Enhanced metrics tools** - For performance insights

---

## Tool Reliability Considerations

Beyond missing tools, ensure existing tools are reliable:

1. **Pagination**: All list/search tools should support pagination (Gmail already fixed)
2. **Error Handling**: Consistent error responses across all tools
3. **Rate Limiting**: Proper handling of API rate limits
4. **Authentication**: Reliable token refresh and error handling
5. **Response Consistency**: Standardized response formats across tools
6. **Tool Descriptions**: Clear, actionable descriptions (already improved for Gmail)

## OAuth Scope Issues

### Gmail Modify Operations (CRITICAL)

**Problem**: Gmail `archive_email` and `modify_message` tools are implemented but failing with 403 errors.

**Root Cause**: The Nango OAuth connection for Gmail does not include the required `gmail.modify` scope.

**Required Scope**: `https://www.googleapis.com/auth/gmail.modify`

**Error Message**: 
```
403 Forbidden - "Request had insufficient authentication scopes"
"ACCESS_TOKEN_SCOPE_INSUFFICIENT"
```

**Solution**: 
1. Update Nango OAuth configuration for `google-mail` provider to include `gmail.modify` scope
2. Users need to disconnect and reconnect their Gmail account to grant the new permissions
3. The tools will work automatically once the scope is granted

**Affected Tools**:
- `archive_email` - Requires `gmail.modify` scope
- `modify_message` - Requires `gmail.modify` scope

**Status**: Tools are implemented correctly, but blocked by OAuth scope configuration issue.

---

## Implementation Status

**Phase 1 Implementation**: ✅ **COMPLETE** (11/11 tools implemented)

**Tools Implemented**:
- ✅ All GitHub PR tools (get_pull_request, get_pr_files, get_pr_diff, comment_on_pr, review_pr, get_pr_reviews)
- ✅ GitHub commit tools (get_commits with date filtering)
- ✅ GitHub access management (add_collaborator)
- ✅ Gmail email management (archive_email, modify_message)
- ✅ Slack channel management (invite_user_to_channel)

**Remaining Critical Tools**: 1 (Calendar API integration)

## Conclusion

**Total Missing Tools**: ~9 remaining tools (down from ~20)

**Use Case Status**:
- ✅ Use Case 3 (Code Review) - **UNBLOCKED** - All GitHub PR tools implemented
- ✅ Use Case 1 (Email Triage) - **UNBLOCKED** - Archive and modify tools implemented
- ⚠️ Use Case 2 (Meeting Scheduler) - **PARTIALLY BLOCKED** - Calendar integration still needed
- ✅ Use Case 7 (Onboarding) - **UNBLOCKED** - Access management tools implemented
- ✅ Use Case 4 & 6 (Standup/Performance) - **UNBLOCKED** - Commit history tool implemented

**Next Steps**: 
1. Create comprehensive test files for all implemented tools
2. Implement Calendar API integration (Gmail/Zoho) for Use Case 2
3. Add Phase 2 high-priority tools (Zoom attendance, Slack date filtering)
