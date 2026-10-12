# Task Description

This project is a significant step up from a basic chatbot. You will build a **specialised chatbot** that uses **advanced RAG techniques** and **tool calling** to provide domain-specific assistance. The goal is something that could be valuable in a real-world context.

**Stack:** LangChain + your framework of choice (Streamlit or Next.js), implementing advanced RAG techniques.
**Intended editor:** VS Code.

## What the chatbot will do

- Implement advanced RAG with **query translation** and **structured retrieval**
- Include **tool calling** for practical tasks
- Focus on a **specific domain** or use case
- Provide detailed, context-aware responses

### Example use cases

Feel free to create your own.

| Bot | Description |
|---|---|
| Career Consultant | Uses World Economic Forum reports and job market data to give career advice |
| Technical Documentation Assistant | Helps developers understand and work with specific frameworks or libraries |
| Financial Advisor | Analyses market trends and provides investment insights |
| Healthcare Information Assistant | Provides accurate medical information from verified sources |
| Legal Research Assistant | Helps with legal queries using case law and legal documents |

---

## Core requirements

### 1. RAG implementation
- Create a knowledge base relevant to your domain
- Implement standard document retrieval with embeddings
- Use chunking strategies and similarity search

### 2. Tool calling
- Implement **at least 3** different tool calls
- Functions should be relevant to your domain
- Examples: data analysis, calculations, API integrations

### 3. Domain specialisation
- Choose a specific domain or use case
- Create a focused knowledge base
- Implement domain-specific prompts and responses
- Add relevant security measures for your domain

### 4. Technical implementation
- Use **LangChain with OpenRouter** (OpenAI-compatible SDK) for LLM integration
- Implement proper error handling
- Include user input validation

### 5. User interface
- Create an intuitive interface using Streamlit or Next.js
- Show relevant context and sources
- Display tool call results
- Include progress indicators for long operations

---

## Optional tasks

Attempt these only once the core functionality works. They are sorted by difficulty.

> **Caution:** Some medium/hard tasks may involve concepts or libraries introduced in later sections, or may require outside research.

### Easy
- Add conversation history and export functionality
- Add visualisation of the RAG process
- Include source citations in responses
- Add an interactive help feature or chatbot guide

### Medium
- Implement multi-model support (OpenAI, Anthropic, etc.)
- Add real-time data updates to the knowledge base
- Protect the app against prompt injection
- Add user authentication and personalisation
- Calculate and display token usage and costs
- Add visualisation of tool call results
- Implement conversation export in various formats (PDF, CSV, JSON)
- Connect to tools from a publicly available remote MCP server
- Implement rate limiting and API key management
- Add logging and monitoring

### Hard
- Employ hybrid search
- Implement A/B testing for different RAG strategies
- Add automated knowledge base updates
- Add multi-language support
- Implement an advanced analytics dashboard
- Implement your tools (functions) as MCP servers
- Implement an evaluation of your RAG system (RAGAs or otherwise)

> **Bonus:** for maximum points, implement **at least 2 medium and 1 hard** optional task.

---

## Evaluation criteria

### Understanding core concepts
- Understands the basic principles of how RAG works
- Can explain the tool-calling implementation clearly
- Demonstrates good code organisation practices
- Can identify potential error scenarios and edge cases

### Technical implementation
- Knows how to use a front-end library, using their own knowledge and/or external resources
- The project works as intended: you can chat with the chatbot and get answers
- Has created a relevant knowledge base for the domain
- Has implemented appropriate security considerations

### Reflection and improvement
- Understands the potential problems with the application
- Can offer suggestions for improving the code and the project
