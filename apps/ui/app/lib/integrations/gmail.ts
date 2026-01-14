/**
 * Gmail Integration
 *
 * Handles Gmail API operations for email management
 */

import { google } from "googleapis";

export interface GmailMessage {
  id: string;
  threadId: string;
  from: string;
  to: string[];
  cc?: string[];
  bcc?: string[];
  subject: string;
  body: string;
  snippet: string;
  date: string;
  labels: string[];
  isRead: boolean;
  isStarred: boolean;
  hasAttachments: boolean;
}

export interface SendEmailParams {
  to: string | string[];
  subject: string;
  body: string;
  cc?: string[];
  bcc?: string[];
  replyTo?: string;
  isHtml?: boolean;
}

export interface DraftEmailParams {
  to: string | string[];
  subject: string;
  body: string;
  cc?: string[];
  bcc?: string[];
}

/**
 * Gmail Service
 */
export class GmailService {
  private gmail: any;

  constructor(accessToken: string) {
    const auth = new google.auth.OAuth2();
    auth.setCredentials({ access_token: accessToken });
    this.gmail = google.gmail({ version: "v1", auth });
  }

  /**
   * Send an email
   */
  async sendEmail(params: SendEmailParams): Promise<{ id: string; threadId: string }> {
    try {
      const { to, subject, body, cc, bcc, replyTo, isHtml = true } = params;

      // Build email message
      const recipients = Array.isArray(to) ? to.join(", ") : to;
      const ccRecipients = cc ? cc.join(", ") : "";
      const bccRecipients = bcc ? bcc.join(", ") : "";

      const messageParts = [
        `To: ${recipients}`,
        cc && cc.length > 0 ? `Cc: ${ccRecipients}` : "",
        bcc && bcc.length > 0 ? `Bcc: ${bccRecipients}` : "",
        replyTo ? `Reply-To: ${replyTo}` : "",
        `Subject: ${subject}`,
        `Content-Type: text/${isHtml ? "html" : "plain"}; charset=utf-8`,
        "",
        body,
      ].filter(Boolean);

      const message = messageParts.join("\r\n");

      // Encode message in base64url
      const encodedMessage = Buffer.from(message)
        .toString("base64")
        .replace(/\+/g, "-")
        .replace(/\//g, "_")
        .replace(/=+$/, "");

      const response = await this.gmail.users.messages.send({
        userId: "me",
        requestBody: {
          raw: encodedMessage,
        },
      });

      console.log("[Gmail] Email sent:", response.data.id);
      return {
        id: response.data.id,
        threadId: response.data.threadId,
      };
    } catch (error) {
      console.error("[Gmail] Failed to send email:", error);
      throw new Error(
        `Failed to send email: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Create email draft
   */
  async createDraft(params: DraftEmailParams): Promise<{ id: string }> {
    try {
      const { to, subject, body, cc, bcc } = params;

      const recipients = Array.isArray(to) ? to.join(", ") : to;
      const ccRecipients = cc ? cc.join(", ") : "";
      const bccRecipients = bcc ? bcc.join(", ") : "";

      const messageParts = [
        `To: ${recipients}`,
        cc && cc.length > 0 ? `Cc: ${ccRecipients}` : "",
        bcc && bcc.length > 0 ? `Bcc: ${bccRecipients}` : "",
        `Subject: ${subject}`,
        "Content-Type: text/html; charset=utf-8",
        "",
        body,
      ].filter(Boolean);

      const message = messageParts.join("\r\n");
      const encodedMessage = Buffer.from(message)
        .toString("base64")
        .replace(/\+/g, "-")
        .replace(/\//g, "_")
        .replace(/=+$/, "");

      const response = await this.gmail.users.drafts.create({
        userId: "me",
        requestBody: {
          message: {
            raw: encodedMessage,
          },
        },
      });

      console.log("[Gmail] Draft created:", response.data.id);
      return { id: response.data.id };
    } catch (error) {
      console.error("[Gmail] Failed to create draft:", error);
      throw new Error(
        `Failed to create draft: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Get email by ID
   */
  async getMessage(messageId: string): Promise<GmailMessage> {
    try {
      const response = await this.gmail.users.messages.get({
        userId: "me",
        id: messageId,
        format: "full",
      });

      return this.parseMessage(response.data);
    } catch (error) {
      console.error("[Gmail] Failed to get message:", error);
      throw new Error(
        `Failed to get message: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * List emails with filters
   */
  async listMessages(options: {
    query?: string;
    maxResults?: number;
    labelIds?: string[];
    pageToken?: string;
  }): Promise<{ messages: GmailMessage[]; nextPageToken?: string }> {
    try {
      const response = await this.gmail.users.messages.list({
        userId: "me",
        q: options.query || "",
        maxResults: options.maxResults || 50,
        labelIds: options.labelIds,
        pageToken: options.pageToken,
      });

      const messageIds = response.data.messages || [];

      // Fetch full message details
      const messages = await Promise.all(
        messageIds.map((msg: any) => this.getMessage(msg.id))
      );

      return {
        messages,
        nextPageToken: response.data.nextPageToken,
      };
    } catch (error) {
      console.error("[Gmail] Failed to list messages:", error);
      throw new Error(
        `Failed to list messages: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Get unread emails
   */
  async getUnreadEmails(maxResults: number = 50): Promise<GmailMessage[]> {
    const result = await this.listMessages({
      query: "is:unread",
      maxResults,
    });
    return result.messages;
  }

  /**
   * Get urgent emails (marked as important or from priority senders)
   */
  async getUrgentEmails(maxResults: number = 50): Promise<GmailMessage[]> {
    const result = await this.listMessages({
      query: "is:important is:unread",
      maxResults,
    });
    return result.messages;
  }

  /**
   * Mark email as read
   */
  async markAsRead(messageId: string): Promise<void> {
    try {
      await this.gmail.users.messages.modify({
        userId: "me",
        id: messageId,
        requestBody: {
          removeLabelIds: ["UNREAD"],
        },
      });

      console.log("[Gmail] Message marked as read:", messageId);
    } catch (error) {
      console.error("[Gmail] Failed to mark as read:", error);
      throw new Error(
        `Failed to mark as read: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Mark email as unread
   */
  async markAsUnread(messageId: string): Promise<void> {
    try {
      await this.gmail.users.messages.modify({
        userId: "me",
        id: messageId,
        requestBody: {
          addLabelIds: ["UNREAD"],
        },
      });

      console.log("[Gmail] Message marked as unread:", messageId);
    } catch (error) {
      console.error("[Gmail] Failed to mark as unread:", error);
      throw new Error(
        `Failed to mark as unread: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Archive emails (remove from inbox)
   */
  async archiveMessages(messageIds: string[]): Promise<void> {
    try {
      await Promise.all(
        messageIds.map((id) =>
          this.gmail.users.messages.modify({
            userId: "me",
            id,
            requestBody: {
              removeLabelIds: ["INBOX"],
            },
          })
        )
      );

      console.log(`[Gmail] Archived ${messageIds.length} messages`);
    } catch (error) {
      console.error("[Gmail] Failed to archive messages:", error);
      throw new Error(
        `Failed to archive messages: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Delete emails
   */
  async deleteMessages(messageIds: string[]): Promise<void> {
    try {
      await Promise.all(
        messageIds.map((id) =>
          this.gmail.users.messages.trash({
            userId: "me",
            id,
          })
        )
      );

      console.log(`[Gmail] Deleted ${messageIds.length} messages`);
    } catch (error) {
      console.error("[Gmail] Failed to delete messages:", error);
      throw new Error(
        `Failed to delete messages: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  /**
   * Search emails
   */
  async searchEmails(query: string, maxResults: number = 50): Promise<GmailMessage[]> {
    const result = await this.listMessages({ query, maxResults });
    return result.messages;
  }

  /**
   * Generate AI reply suggestion
   */
  async generateReplySuggestion(messageId: string): Promise<string> {
    try {
      // Get original message
      const message = await this.getMessage(messageId);

      // TODO: Use Claude API to generate intelligent reply
      // For now, return a simple template
      return `Thank you for your email regarding "${message.subject}". I'll look into this and get back to you shortly.`;
    } catch (error) {
      console.error("[Gmail] Failed to generate reply:", error);
      throw new Error(
        `Failed to generate reply: ${error instanceof Error ? error.message : "Unknown error"}`
      );
    }
  }

  // ========== Helper Methods ==========

  /**
   * Parse Gmail API message to our format
   */
  private parseMessage(data: any): GmailMessage {
    const headers = data.payload.headers;

    const getHeader = (name: string): string => {
      const header = headers.find(
        (h: any) => h.name.toLowerCase() === name.toLowerCase()
      );
      return header?.value || "";
    };

    const from = getHeader("From");
    const to = getHeader("To").split(",").map((e: string) => e.trim());
    const cc = getHeader("Cc").split(",").map((e: string) => e.trim()).filter(Boolean);
    const bcc = getHeader("Bcc").split(",").map((e: string) => e.trim()).filter(Boolean);
    const subject = getHeader("Subject");
    const date = getHeader("Date");

    // Extract body
    let body = "";
    if (data.payload.body?.data) {
      body = Buffer.from(data.payload.body.data, "base64").toString("utf-8");
    } else if (data.payload.parts) {
      const textPart = data.payload.parts.find(
        (part: any) => part.mimeType === "text/plain" || part.mimeType === "text/html"
      );
      if (textPart?.body?.data) {
        body = Buffer.from(textPart.body.data, "base64").toString("utf-8");
      }
    }

    return {
      id: data.id,
      threadId: data.threadId,
      from,
      to,
      cc: cc.length > 0 ? cc : undefined,
      bcc: bcc.length > 0 ? bcc : undefined,
      subject,
      body,
      snippet: data.snippet,
      date,
      labels: data.labelIds || [],
      isRead: !data.labelIds?.includes("UNREAD"),
      isStarred: data.labelIds?.includes("STARRED"),
      hasAttachments: data.payload.parts?.some((part: any) => part.filename) || false,
    };
  }
}

/**
 * Get Gmail client for user
 */
export async function getGmailClient(userId: string): Promise<GmailService> {
  const accessToken = await getUserGoogleAccessToken(userId);

  if (!accessToken) {
    throw new Error("User is not connected to Gmail");
  }

  return new GmailService(accessToken);
}

/**
 * Get user's Google access token
 * TODO: Implement OAuth flow and token storage
 */
async function getUserGoogleAccessToken(userId: string): Promise<string | null> {
  console.warn("[Gmail] OAuth not implemented - returning null token");
  return null;
}
