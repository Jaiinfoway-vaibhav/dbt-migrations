# Synthetic Data Guide

## Overview

To reduce API costs during development, the system can use **LLM-powered synthetic data** instead of calling expensive MCP/Nango APIs. This uses OpenRouter (Claude) to generate realistic, varied fake data that mimics real-world patterns.

## Why Use Synthetic Data?

1. **💰 Save API Costs**: Nango and MCP API calls can be expensive during development
2. **⚡ Faster Development**: No waiting for external APIs
3. **🧪 Consistent Testing**: Same data structure every time
4. **🔒 Privacy**: No need to connect real accounts during development

## How to Enable

### Option 1: Environment Variable (Recommended)

Set in your `.env` file:

```bash
USE_SYNTHETIC_DATA=true
```

### Option 2: Configuration

Edit `services/daily-briefing/src/config.py`:

```python
use_synthetic_data: bool = True
```

## What Data Gets Generated

The LLM-powered synthetic data generator creates realistic and varied content on each run:

### **Emails** (25-35 per collection)
- **LLM-generated subjects** - Unique, contextual email subjects on each run
- **LLM-generated body snippets** - Natural email previews matching the subject
- Gmail and Zoho emails
- Priority labels (urgent, high, normal)
- Team member senders
- Read/unread status
- Attachments (20% of emails)

### **Slack Messages** (12-18 per collection)
- **LLM-generated messages** - Natural team communication varying on each run
- Various channels (#general, #engineering, #product, etc.)
- Thread conversations
- Emoji reactions
- Mentions and links

### **Tasks** (14-20 per collection)
- **LLM-generated task titles** - Realistic feature/bug/task descriptions
- ClickUp-style tasks
- Project assignments
- Priorities and statuses
- Due dates
- Sprint assignments

### **Meetings** (2-5 per collection)
- **LLM-generated meeting titles and agendas** - Contextual meeting content
- Zoom-style meetings
- 30/60/90 minute durations
- Participant lists
- Recording URLs (30% of meetings)

### **Documents** (3-8 per collection)
- **LLM-generated document names** - Realistic file names for projects
- Google Drive / Notion documents
- Various file types (docx, pdf, figma, xlsx)
- Modification timestamps
- Team member modifiers

## Realistic Context

The synthetic data includes:

- **Team Members**:
  - Vishal Kumar (Senior Developer)
  - Priya Singh (Product Manager)
  - Rahul Sharma (Tech Lead)
  - Anita Desai (UX Designer)
  - Amit Patel (Backend Engineer)

- **Projects**:
  - Intellibooks Platform (internal)
  - Acme Corp Integration (client)
  - TechStartup MVP (client)
  - Internal DevOps (internal)

- **Clients**:
  - Acme Corp (Sarah Johnson)
  - TechStartup Inc (Mike Chen)
  - Global Finance Ltd (David Lee)

## AI Processing Still Works!

Even with synthetic data:
- ✅ Entity extraction works (extracts people, projects, topics)
- ✅ Insight generation works (detects patterns, risks, priorities)
- ✅ Knowledge graph building works
- ✅ Correlation detection works

The only difference is the **source of the raw data** - synthetic instead of real APIs.

## Example Usage

```bash
# Trigger data collection with synthetic data
curl -X POST "http://localhost:8008/api/daily-briefing/generate?user_id=vaibhav.srivastava@jaiinfoway.com&hours=168"
```

The logs will show:
```
🎭 Using SYNTHETIC DATA for user vaibhav.srivastava@jaiinfoway.com (last 168 hours)
```

## When to Switch to Real Data

Switch to real data (`USE_SYNTHETIC_DATA=false`) when:

1. **Testing integrations**: Need to verify actual MCP/Nango connections
2. **User acceptance testing**: Showing real data to stakeholders
3. **Production deployment**: Live environment needs real data
4. **Demo with real accounts**: Showing actual connected services

## Cost Comparison

| Mode | Cost per Collection | Use Case |
|------|---------------------|----------|
| **Synthetic** | $0 | Development, testing, demos |
| **Real API** | ~$0.50-2.00 | Production, UAT, integration testing |

**Estimated savings**: If you trigger collection 50 times during development, you save **$25-100** by using synthetic data.

## Customization

To customize the synthetic data, edit:

```
services/daily-briefing/src/collectors/synthetic_data_generator.py
```

You can modify:
- Team member names and emails
- Project names
- Email/message templates
- Task titles
- Meeting formats

## Important Notes

1. **LLM-powered variety**: Each collection generates unique, varied content via Claude
2. **Timestamps vary**: Activities are distributed across the time range
3. **No real connections needed**: Works offline (only needs OpenRouter API key)
4. **Database storage works**: All data gets stored in PostgreSQL normally
5. **Analytics dashboard shows synthetic data**: Charts/graphs will display the fake data
6. **Fallback system**: If LLM calls fail, gracefully falls back to template-based generation
7. **Cost**: Adds ~$0.02-0.05 per generation in OpenRouter costs (vs $0.50-2.00 for real MCP/Nango calls)

## Troubleshooting

**Issue**: Still seeing Nango API calls
- **Solution**: Make sure `.env` has `USE_SYNTHETIC_DATA=true` and restart the service

**Issue**: No data generated
- **Solution**: Check logs for errors in synthetic_data_generator.py

**Issue**: Want different data patterns
- **Solution**: Edit the templates in `SyntheticDataGenerator` class

## Back to Real Data

To switch back:

```bash
# In .env file
USE_SYNTHETIC_DATA=false
```

Then restart the daily-briefing service.

---

**Last Updated**: January 6, 2026
**Author**: Claude Code Assistant
