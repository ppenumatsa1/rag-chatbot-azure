# User Flow Document

## 1. User Authentication
- **Step 1:** User navigates to the web application.
- **Step 2:** User sees a login page.
- **Step 3:** Microsoft Entra is used for authentication.
- **Step 4:** Upon successful login, an in-memory token is stored on the frontend.
- **Step 5:** User is redirected to the main application dashboard.

## 2. Chat Interaction
- **Option A: Multi-turn Chatbot**
  - **Step 1:** User selects the general chat interface from the dashboard.
  - **Step 2:** User enters a query, starting a multi-turn conversation.
  - **Step 3:** The backend relays the query to Azure Open AI (GPT 4o-mini & GPT-40) and returns responses.
  - **Step 4:** Conversation history is stored in Azure Cosmos.

- **Option B: Chatting Over Uploaded Files**
  - **Step 1:** User uploads file(s) using the file upload feature.
  - **Step 2:** After processing and indexing, the user enters a special chat mode.
  - **Step 3:** In file-chat mode, queries retrieve context and responses based on uploaded file content.
    
## 3. File Upload and Processing
- **Step 1:** User selects the file upload option.
- **Step 2:** The user uploads one or more files (PDF and text formats only).
- **Step 3:** The system validates the uploaded files (file type and size).
- **Step 4:** For files larger than 5 MB, chunking is applied before processing.
- **Step 5:** Files are stored in Azure Blob Storage.
- **Step 6:** Files are processed to generate vector embeddings.
- **Step 7:** Embeddings are stored in Azure AI Search for file-based querying.

## 4. Error Handling & Feedback
- **Scenario:** If authentication fails, display an error message.
- **Scenario:** If file upload or processing fails (invalid format, file too large, etc.), provide clear feedback.
- **Scenario:** Log all errors for monitoring and debugging.