# Sample Prompts for Agentic RAG Assistant

This file contains example queries that demonstrate the assistant's capabilities across different tools and output formats.

## 📝 Summarization Examples

### Basic Summarization

```
"Summarize the key findings from the documents"
"What are the main points from the uploaded files?"
"Give me a brief overview of the content"
"Provide a summary of the research data"
```

### Length-Specific Requests

```
"Give me a short summary of the project status"
"Provide a detailed comprehensive analysis"
"Create a brief tldr of the quarterly report"
"I need a thorough breakdown of the technical specifications"
```

## 💬 Slack Formatting Examples

### Team Updates

```
"Create a slack update about the project progress"
"Write a brief slack message for the team standup"
"Send a quick slack dm about the meeting notes"
"Format this as a slack status update"
```

### Specific Slack Requests

```
"Summarize this for slack - keep it short"
"Create a slack-style bullet point summary"
"Write a concise slack message about the findings"
"Format the results for our team slack channel"
```

## 📧 Email Formatting Examples

### Executive Communication

```
"Write an email to leadership about the quarterly results"
"Compose an email to management summarizing the project status"
"Create a formal email report for executives"
"Draft an email to stakeholders about the findings"
```

### Specific Email Requests

```
"Send this as an email to the board with subject: Q3 Update"
"Format as an email to leadership about budget concerns"
"Create an email report for the compliance team"
"Write a professional email summarizing the technical review"
```

## 🔍 Clarification Examples

### Insufficient Context

```
"What should I do?" (triggers clarify - no context)
"Tell me about it" (triggers clarify - vague request)
"Give me information" (triggers clarify - no specific query)
```

## 🎯 Mixed Intent Examples

### Context-Dependent Routing

```
"How should I communicate the budget cuts to the team?"
# → Likely routes to slack format for team communication

"What's the executive summary for the board meeting?"
# → Likely routes to email format for formal communication

"Analyze the technical architecture and provide recommendations"
# → Routes to summarization tool

"Create a project update email for the CEO with subject: Weekly Status"
# → Routes to email tool with extracted subject
```

## 📊 Real-World Scenarios

### Business Intelligence

```
"What were the key performance indicators this quarter?"
"Analyze the sales data and highlight trends"
"Summarize the customer feedback from the surveys"
"What are the main risks identified in the audit report?"
```

### Technical Documentation

```
"Explain the system architecture requirements"
"What are the security considerations mentioned?"
"Summarize the API documentation changes"
"List the deployment prerequisites"
```

### Compliance & Reporting

```
"What compliance issues were identified?"
"Summarize the regulatory changes for leadership"
"Create an email about the audit findings for the compliance team"
"What actions are required based on the advisory document?"
```

## 🛠️ Testing the Controller

### Tool Selection Testing

To verify the controller routes queries correctly:

1. **Summarization**: Use queries with "summarize", "overview", "key points"
2. **Slack Format**: Include "slack", "team update", "standup", "dm"
3. **Email Format**: Include "email", "leadership", "management", "formal"
4. **Clarification**: Use vague queries or queries without uploaded context

### Advanced Features Testing

```
# Test subject extraction
"Send an email to management with subject: Critical Security Update"

# Test length detection
"Give me a detailed comprehensive analysis" (should trigger long format)
"Brief summary please" (should trigger short format)

# Test context dependency
Upload documents first, then ask:
"What should the team know about this?" (context-aware routing)
```

## 💡 Usage Tips

- **Be Specific**: More specific queries get better tool routing
- **Include Context Clues**: Mention "slack", "email", "team", "leadership" for format hints
- **Specify Length**: Use "brief", "detailed", "comprehensive" to control output length
- **Test Edge Cases**: Try vague queries to see clarification responses

These examples demonstrate the full range of the assistant's capabilities and can be used for testing, demonstrations, or as templates for real-world usage.
