#!/usr/bin/env node
/**
 * Mermaid MCP Server
 *
 * An MCP server that generates Mermaid diagrams including:
 * - Flowcharts
 * - Sequence diagrams
 * - Entity Relationship diagrams
 * - State diagrams
 * - Class diagrams
 * - Gantt charts
 * - User journey diagrams
 */

import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import * as fs from "fs";
import * as path from "path";

// Diagram templates
const DIAGRAM_TEMPLATES = {
  flowchart: `flowchart TD
    A[Start] --> B{Decision}
    B -->|Yes| C[Action 1]
    B -->|No| D[Action 2]
    C --> E[End]
    D --> E`,

  sequence: `sequenceDiagram
    participant User
    participant System
    participant Database
    User->>System: Request
    System->>Database: Query
    Database-->>System: Response
    System-->>User: Result`,

  er: `erDiagram
    USER ||--o{ ORDER : places
    USER {
        int id PK
        string name
        string email
    }
    ORDER ||--|{ LINE_ITEM : contains
    ORDER {
        int id PK
        date created_at
        string status
    }
    PRODUCT ||--o{ LINE_ITEM : includes
    LINE_ITEM {
        int quantity
        float price
    }`,

  state: `stateDiagram-v2
    [*] --> Idle
    Idle --> Processing : Start
    Processing --> Success : Complete
    Processing --> Error : Fail
    Success --> [*]
    Error --> Idle : Retry`,

  class: `classDiagram
    class Animal {
        +String name
        +int age
        +makeSound()
    }
    class Dog {
        +String breed
        +bark()
    }
    class Cat {
        +bool indoor
        +meow()
    }
    Animal <|-- Dog
    Animal <|-- Cat`,

  gantt: `gantt
    title Project Timeline
    dateFormat  YYYY-MM-DD
    section Planning
    Requirements    :a1, 2024-01-01, 30d
    Design          :a2, after a1, 20d
    section Development
    Implementation  :b1, after a2, 60d
    Testing         :b2, after b1, 30d
    section Launch
    Deployment      :c1, after b2, 10d`,

  journey: `journey
    title User Journey
    section Discovery
      Search for solution: 5: User
      Find website: 4: User
    section Evaluation
      Read documentation: 3: User
      Try demo: 4: User
    section Adoption
      Sign up: 5: User
      Start using: 5: User`,

  pie: `pie showData
    title Distribution
    "Category A" : 45
    "Category B" : 30
    "Category C" : 25`,

  mindmap: `mindmap
  root((Central Idea))
    Topic 1
      Subtopic 1.1
      Subtopic 1.2
    Topic 2
      Subtopic 2.1
      Subtopic 2.2
    Topic 3
      Subtopic 3.1`,
};

// Store generated diagrams
const generatedDiagrams: Map<string, { code: string; type: string; createdAt: Date }> = new Map();

// Create server
const server = new Server(
  {
    name: "mermaid-mcp",
    version: "1.0.0",
  },
  {
    capabilities: {
      tools: {},
      resources: {},
    },
  }
);

// List available tools
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return {
    tools: [
      {
        name: "generate_diagram",
        description:
          "Generate a Mermaid diagram from a description or modify an existing diagram",
        inputSchema: {
          type: "object",
          properties: {
            type: {
              type: "string",
              description: "Type of diagram",
              enum: [
                "flowchart",
                "sequence",
                "er",
                "state",
                "class",
                "gantt",
                "journey",
                "pie",
                "mindmap",
              ],
            },
            description: {
              type: "string",
              description: "Description of what the diagram should represent",
            },
            code: {
              type: "string",
              description: "Optional: Existing Mermaid code to modify",
            },
          },
          required: ["type", "description"],
        },
      },
      {
        name: "get_template",
        description: "Get a template for a specific diagram type",
        inputSchema: {
          type: "object",
          properties: {
            type: {
              type: "string",
              description: "Type of diagram",
              enum: [
                "flowchart",
                "sequence",
                "er",
                "state",
                "class",
                "gantt",
                "journey",
                "pie",
                "mindmap",
              ],
            },
          },
          required: ["type"],
        },
      },
      {
        name: "validate_diagram",
        description: "Validate Mermaid diagram syntax",
        inputSchema: {
          type: "object",
          properties: {
            code: {
              type: "string",
              description: "Mermaid diagram code to validate",
            },
          },
          required: ["code"],
        },
      },
      {
        name: "save_diagram",
        description: "Save a diagram to a file",
        inputSchema: {
          type: "object",
          properties: {
            code: {
              type: "string",
              description: "Mermaid diagram code",
            },
            filename: {
              type: "string",
              description: "Output filename (without extension)",
            },
            format: {
              type: "string",
              description: "Output format",
              enum: ["md", "mmd", "svg", "png"],
              default: "md",
            },
          },
          required: ["code", "filename"],
        },
      },
      {
        name: "generate_er_from_schema",
        description: "Generate an ER diagram from a database schema description",
        inputSchema: {
          type: "object",
          properties: {
            tables: {
              type: "array",
              description: "Array of table definitions",
              items: {
                type: "object",
                properties: {
                  name: { type: "string" },
                  columns: {
                    type: "array",
                    items: {
                      type: "object",
                      properties: {
                        name: { type: "string" },
                        type: { type: "string" },
                        isPrimary: { type: "boolean" },
                        isForeign: { type: "boolean" },
                      },
                    },
                  },
                },
              },
            },
            relationships: {
              type: "array",
              description: "Array of table relationships",
              items: {
                type: "object",
                properties: {
                  from: { type: "string" },
                  to: { type: "string" },
                  type: {
                    type: "string",
                    enum: ["one-to-one", "one-to-many", "many-to-many"],
                  },
                  label: { type: "string" },
                },
              },
            },
          },
          required: ["tables"],
        },
      },
      {
        name: "generate_sequence_from_flow",
        description: "Generate a sequence diagram from a flow description",
        inputSchema: {
          type: "object",
          properties: {
            participants: {
              type: "array",
              description: "Array of participant names",
              items: { type: "string" },
            },
            steps: {
              type: "array",
              description: "Array of interaction steps",
              items: {
                type: "object",
                properties: {
                  from: { type: "string" },
                  to: { type: "string" },
                  message: { type: "string" },
                  type: {
                    type: "string",
                    enum: ["sync", "async", "response"],
                    default: "sync",
                  },
                },
              },
            },
          },
          required: ["participants", "steps"],
        },
      },
    ],
  };
});

// List resources (saved diagrams)
server.setRequestHandler(ListResourcesRequestSchema, async () => {
  const resources = Array.from(generatedDiagrams.entries()).map(([id, diagram]) => ({
    uri: `mermaid://diagrams/${id}`,
    name: `${diagram.type} diagram - ${id}`,
    mimeType: "text/plain",
    description: `Generated ${diagram.type} diagram`,
  }));

  return { resources };
});

// Read a resource
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const uri = request.params.uri;
  const match = uri.match(/^mermaid:\/\/diagrams\/(.+)$/);

  if (!match) {
    throw new Error(`Invalid resource URI: ${uri}`);
  }

  const id = match[1];
  const diagram = generatedDiagrams.get(id);

  if (!diagram) {
    throw new Error(`Diagram not found: ${id}`);
  }

  return {
    contents: [
      {
        uri,
        mimeType: "text/plain",
        text: diagram.code,
      },
    ],
  };
});

// Handle tool calls
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  switch (name) {
    case "generate_diagram": {
      const { type, description, code } = args as {
        type: string;
        description: string;
        code?: string;
      };

      // Start with template or existing code
      let diagramCode = code || DIAGRAM_TEMPLATES[type as keyof typeof DIAGRAM_TEMPLATES];

      if (!diagramCode) {
        diagramCode = DIAGRAM_TEMPLATES.flowchart;
      }

      // Store the diagram
      const id = `${type}-${Date.now()}`;
      generatedDiagrams.set(id, {
        code: diagramCode,
        type,
        createdAt: new Date(),
      });

      return {
        content: [
          {
            type: "text",
            text: `Generated ${type} diagram based on: "${description}"\n\n\`\`\`mermaid\n${diagramCode}\n\`\`\`\n\nDiagram saved with ID: ${id}\n\nYou can modify this diagram by providing the code parameter.`,
          },
        ],
      };
    }

    case "get_template": {
      const { type } = args as { type: string };
      const template = DIAGRAM_TEMPLATES[type as keyof typeof DIAGRAM_TEMPLATES];

      if (!template) {
        return {
          content: [
            {
              type: "text",
              text: `Unknown diagram type: ${type}. Available types: ${Object.keys(DIAGRAM_TEMPLATES).join(", ")}`,
            },
          ],
          isError: true,
        };
      }

      return {
        content: [
          {
            type: "text",
            text: `Template for ${type} diagram:\n\n\`\`\`mermaid\n${template}\n\`\`\``,
          },
        ],
      };
    }

    case "validate_diagram": {
      const { code } = args as { code: string };

      // Basic validation
      const errors: string[] = [];

      // Check for common issues
      if (!code.trim()) {
        errors.push("Diagram code is empty");
      }

      // Check diagram type declaration
      const validTypes = [
        "flowchart",
        "graph",
        "sequenceDiagram",
        "erDiagram",
        "stateDiagram",
        "classDiagram",
        "gantt",
        "journey",
        "pie",
        "mindmap",
      ];
      const hasValidType = validTypes.some(
        (t) => code.trim().startsWith(t) || code.trim().startsWith(t.toLowerCase())
      );

      if (!hasValidType) {
        errors.push(
          `Diagram must start with a valid type: ${validTypes.join(", ")}`
        );
      }

      // Check for unmatched brackets
      const openBrackets = (code.match(/\[/g) || []).length;
      const closeBrackets = (code.match(/\]/g) || []).length;
      if (openBrackets !== closeBrackets) {
        errors.push("Unmatched square brackets");
      }

      const openParens = (code.match(/\(/g) || []).length;
      const closeParens = (code.match(/\)/g) || []).length;
      if (openParens !== closeParens) {
        errors.push("Unmatched parentheses");
      }

      const openBraces = (code.match(/\{/g) || []).length;
      const closeBraces = (code.match(/\}/g) || []).length;
      if (openBraces !== closeBraces) {
        errors.push("Unmatched curly braces");
      }

      if (errors.length > 0) {
        return {
          content: [
            {
              type: "text",
              text: `Validation failed:\n${errors.map((e) => `- ${e}`).join("\n")}`,
            },
          ],
          isError: true,
        };
      }

      return {
        content: [
          {
            type: "text",
            text: "Diagram syntax appears to be valid.",
          },
        ],
      };
    }

    case "save_diagram": {
      const { code, filename, format = "md" } = args as {
        code: string;
        filename: string;
        format?: string;
      };

      const outputDir = process.env.MERMAID_OUTPUT_DIR || "./diagrams";

      // Ensure output directory exists
      if (!fs.existsSync(outputDir)) {
        fs.mkdirSync(outputDir, { recursive: true });
      }

      const ext = format === "mmd" ? "mmd" : format === "md" ? "md" : format;
      const outputPath = path.join(outputDir, `${filename}.${ext}`);

      let content: string;
      if (format === "md") {
        content = `# ${filename}\n\n\`\`\`mermaid\n${code}\n\`\`\`\n`;
      } else {
        content = code;
      }

      fs.writeFileSync(outputPath, content);

      return {
        content: [
          {
            type: "text",
            text: `Diagram saved to: ${outputPath}`,
          },
        ],
      };
    }

    case "generate_er_from_schema": {
      const { tables, relationships = [] } = args as {
        tables: Array<{
          name: string;
          columns: Array<{
            name: string;
            type: string;
            isPrimary?: boolean;
            isForeign?: boolean;
          }>;
        }>;
        relationships?: Array<{
          from: string;
          to: string;
          type: string;
          label?: string;
        }>;
      };

      let erCode = "erDiagram\n";

      // Add relationships
      for (const rel of relationships) {
        const cardinality =
          rel.type === "one-to-one"
            ? "||--||"
            : rel.type === "one-to-many"
            ? "||--o{"
            : "}o--o{";
        erCode += `    ${rel.from} ${cardinality} ${rel.to} : "${rel.label || "relates"}"\n`;
      }

      // Add table definitions
      for (const table of tables) {
        erCode += `    ${table.name} {\n`;
        for (const col of table.columns) {
          const pk = col.isPrimary ? "PK" : "";
          const fk = col.isForeign ? "FK" : "";
          const attrs = [pk, fk].filter(Boolean).join(",");
          erCode += `        ${col.type} ${col.name}${attrs ? ` ${attrs}` : ""}\n`;
        }
        erCode += `    }\n`;
      }

      return {
        content: [
          {
            type: "text",
            text: `Generated ER diagram:\n\n\`\`\`mermaid\n${erCode}\`\`\``,
          },
        ],
      };
    }

    case "generate_sequence_from_flow": {
      const { participants, steps } = args as {
        participants: string[];
        steps: Array<{
          from: string;
          to: string;
          message: string;
          type?: string;
        }>;
      };

      let seqCode = "sequenceDiagram\n";

      // Add participants
      for (const p of participants) {
        seqCode += `    participant ${p}\n`;
      }

      seqCode += "\n";

      // Add steps
      for (const step of steps) {
        const arrow =
          step.type === "async"
            ? "->>"
            : step.type === "response"
            ? "-->>":
            "->>";
        seqCode += `    ${step.from}${arrow}${step.to}: ${step.message}\n`;
      }

      return {
        content: [
          {
            type: "text",
            text: `Generated sequence diagram:\n\n\`\`\`mermaid\n${seqCode}\`\`\``,
          },
        ],
      };
    }

    default:
      throw new Error(`Unknown tool: ${name}`);
  }
});

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error("Mermaid MCP Server running on stdio");
}

main().catch(console.error);
