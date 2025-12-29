/**
 * Hugging Face MCP Server
 *
 * Provides Hugging Face Hub and Inference API operations through MCP protocol
 *
 * Environment variables:
 * - HUGGINGFACE_TOKEN: Hugging Face API token
 */

import { Server } from '@modelcontextprotocol/sdk/server/index.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import {
  CallToolRequestSchema,
  ListToolsRequestSchema,
  ListResourcesRequestSchema,
  ReadResourceRequestSchema,
} from '@modelcontextprotocol/sdk/types.js';
import { HfInference } from '@huggingface/inference';
import * as hub from '@huggingface/hub';

// Configuration
const config = {
  token: process.env.HUGGINGFACE_TOKEN || '',
};

// Initialize clients
const hf = new HfInference(config.token);

// Tool definitions
const tools = [
  // Hub Tools
  {
    name: 'search_models',
    description: 'Search for models on Hugging Face Hub',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        author: { type: 'string', description: 'Filter by author/organization' },
        filter: { type: 'string', description: 'Filter by task (e.g., text-generation, image-classification)' },
        sort: { type: 'string', enum: ['downloads', 'likes', 'lastModified', 'trending'], default: 'downloads' },
        direction: { type: 'string', enum: ['asc', 'desc'], default: 'desc' },
        limit: { type: 'number', description: 'Number of results', default: 20 },
      },
    },
  },
  {
    name: 'get_model_info',
    description: 'Get detailed information about a model',
    inputSchema: {
      type: 'object',
      properties: {
        modelId: { type: 'string', description: 'Model ID (e.g., google/flan-t5-base)' },
      },
      required: ['modelId'],
    },
  },
  {
    name: 'search_datasets',
    description: 'Search for datasets on Hugging Face Hub',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        author: { type: 'string', description: 'Filter by author/organization' },
        filter: { type: 'string', description: 'Filter by task' },
        sort: { type: 'string', enum: ['downloads', 'likes', 'lastModified', 'trending'], default: 'downloads' },
        limit: { type: 'number', description: 'Number of results', default: 20 },
      },
    },
  },
  {
    name: 'get_dataset_info',
    description: 'Get detailed information about a dataset',
    inputSchema: {
      type: 'object',
      properties: {
        datasetId: { type: 'string', description: 'Dataset ID (e.g., squad)' },
      },
      required: ['datasetId'],
    },
  },
  {
    name: 'search_spaces',
    description: 'Search for Spaces (apps) on Hugging Face Hub',
    inputSchema: {
      type: 'object',
      properties: {
        search: { type: 'string', description: 'Search query' },
        author: { type: 'string', description: 'Filter by author/organization' },
        sort: { type: 'string', enum: ['likes', 'lastModified', 'trending'], default: 'likes' },
        limit: { type: 'number', description: 'Number of results', default: 20 },
      },
    },
  },
  {
    name: 'list_model_files',
    description: 'List files in a model repository',
    inputSchema: {
      type: 'object',
      properties: {
        modelId: { type: 'string', description: 'Model ID' },
        revision: { type: 'string', description: 'Branch or commit', default: 'main' },
      },
      required: ['modelId'],
    },
  },
  // Inference Tools
  {
    name: 'text_generation',
    description: 'Generate text using a language model',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'mistralai/Mistral-7B-Instruct-v0.2' },
        prompt: { type: 'string', description: 'Input prompt' },
        maxNewTokens: { type: 'number', description: 'Maximum tokens to generate', default: 256 },
        temperature: { type: 'number', description: 'Sampling temperature', default: 0.7 },
        topP: { type: 'number', description: 'Top-p sampling', default: 0.95 },
        doSample: { type: 'boolean', description: 'Use sampling', default: true },
      },
      required: ['prompt'],
    },
  },
  {
    name: 'text_classification',
    description: 'Classify text into categories',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'distilbert-base-uncased-finetuned-sst-2-english' },
        text: { type: 'string', description: 'Text to classify' },
      },
      required: ['text'],
    },
  },
  {
    name: 'question_answering',
    description: 'Answer questions based on context',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'deepset/roberta-base-squad2' },
        question: { type: 'string', description: 'Question to answer' },
        context: { type: 'string', description: 'Context containing the answer' },
      },
      required: ['question', 'context'],
    },
  },
  {
    name: 'summarization',
    description: 'Summarize text',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'facebook/bart-large-cnn' },
        text: { type: 'string', description: 'Text to summarize' },
        maxLength: { type: 'number', description: 'Maximum summary length', default: 130 },
        minLength: { type: 'number', description: 'Minimum summary length', default: 30 },
      },
      required: ['text'],
    },
  },
  {
    name: 'translation',
    description: 'Translate text between languages',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID (e.g., Helsinki-NLP/opus-mt-en-fr)' },
        text: { type: 'string', description: 'Text to translate' },
      },
      required: ['model', 'text'],
    },
  },
  {
    name: 'fill_mask',
    description: 'Fill in masked tokens in text',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'bert-base-uncased' },
        text: { type: 'string', description: 'Text with [MASK] token' },
      },
      required: ['text'],
    },
  },
  {
    name: 'sentence_similarity',
    description: 'Compute similarity between sentences',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'sentence-transformers/all-MiniLM-L6-v2' },
        source: { type: 'string', description: 'Source sentence' },
        sentences: { type: 'array', items: { type: 'string' }, description: 'Sentences to compare' },
      },
      required: ['source', 'sentences'],
    },
  },
  {
    name: 'embeddings',
    description: 'Generate embeddings for text',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'sentence-transformers/all-MiniLM-L6-v2' },
        texts: { type: 'array', items: { type: 'string' }, description: 'Texts to embed' },
      },
      required: ['texts'],
    },
  },
  {
    name: 'zero_shot_classification',
    description: 'Classify text without training examples',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'facebook/bart-large-mnli' },
        text: { type: 'string', description: 'Text to classify' },
        candidateLabels: { type: 'array', items: { type: 'string' }, description: 'Possible labels' },
        multiLabel: { type: 'boolean', description: 'Allow multiple labels', default: false },
      },
      required: ['text', 'candidateLabels'],
    },
  },
  {
    name: 'conversational',
    description: 'Have a conversation with a model',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'microsoft/DialoGPT-medium' },
        message: { type: 'string', description: 'User message' },
        pastUserInputs: { type: 'array', items: { type: 'string' }, description: 'Previous user messages' },
        generatedResponses: { type: 'array', items: { type: 'string' }, description: 'Previous bot responses' },
      },
      required: ['message'],
    },
  },
  {
    name: 'image_classification',
    description: 'Classify an image',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'google/vit-base-patch16-224' },
        imageUrl: { type: 'string', description: 'URL of image to classify' },
      },
      required: ['imageUrl'],
    },
  },
  {
    name: 'image_to_text',
    description: 'Generate text description of an image',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'Salesforce/blip-image-captioning-base' },
        imageUrl: { type: 'string', description: 'URL of image' },
      },
      required: ['imageUrl'],
    },
  },
  {
    name: 'text_to_image',
    description: 'Generate an image from text',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'stabilityai/stable-diffusion-2-1' },
        prompt: { type: 'string', description: 'Image description' },
        negativePrompt: { type: 'string', description: 'What to avoid' },
        width: { type: 'number', description: 'Image width', default: 512 },
        height: { type: 'number', description: 'Image height', default: 512 },
      },
      required: ['prompt'],
    },
  },
  {
    name: 'automatic_speech_recognition',
    description: 'Transcribe audio to text',
    inputSchema: {
      type: 'object',
      properties: {
        model: { type: 'string', description: 'Model ID', default: 'openai/whisper-large-v3' },
        audioUrl: { type: 'string', description: 'URL of audio file' },
      },
      required: ['audioUrl'],
    },
  },
];

// Create MCP Server
const server = new Server(
  {
    name: 'huggingface-mcp',
    version: '1.0.0',
  },
  {
    capabilities: {
      tools: {},
      resources: {},
    },
  }
);

// List resources handler
server.setRequestHandler(ListResourcesRequestSchema, async () => {
  return {
    resources: [
      {
        uri: 'huggingface://whoami',
        name: 'Current User',
        description: 'Information about the authenticated user',
        mimeType: 'application/json',
      },
      {
        uri: 'huggingface://tasks',
        name: 'Available Tasks',
        description: 'List of available ML tasks',
        mimeType: 'application/json',
      },
    ],
  };
});

// Read resource handler
server.setRequestHandler(ReadResourceRequestSchema, async (request) => {
  const { uri } = request.params;

  if (uri === 'huggingface://whoami') {
    const response = await fetch('https://huggingface.co/api/whoami-v2', {
      headers: { Authorization: `Bearer ${config.token}` },
    });
    const data = await response.json();
    return {
      contents: [{ uri, mimeType: 'application/json', text: JSON.stringify(data, null, 2) }],
    };
  }

  if (uri === 'huggingface://tasks') {
    const tasks = [
      'text-generation',
      'text-classification',
      'question-answering',
      'summarization',
      'translation',
      'fill-mask',
      'sentence-similarity',
      'feature-extraction',
      'zero-shot-classification',
      'conversational',
      'image-classification',
      'image-to-text',
      'text-to-image',
      'automatic-speech-recognition',
      'text-to-speech',
      'object-detection',
      'image-segmentation',
    ];
    return {
      contents: [{ uri, mimeType: 'application/json', text: JSON.stringify({ tasks }, null, 2) }],
    };
  }

  throw new Error(`Unknown resource: ${uri}`);
});

// List tools handler
server.setRequestHandler(ListToolsRequestSchema, async () => {
  return { tools };
});

// Helper to fetch image as blob
async function fetchImageBlob(url: string): Promise<Blob> {
  const response = await fetch(url);
  return response.blob();
}

// Call tool handler
server.setRequestHandler(CallToolRequestSchema, async (request) => {
  const { name, arguments: args } = request.params;

  try {
    switch (name) {
      case 'search_models': {
        const models: Array<{ id: string; downloads?: number; likes?: number; author?: string; lastModified?: string }> = [];
        const iterator = hub.listModels({
          search: { query: args?.search as string },
          credentials: { accessToken: config.token },
        });

        let count = 0;
        const limit = (args?.limit as number) || 20;

        for await (const model of iterator) {
          models.push({
            id: model.id,
            downloads: model.downloads,
            likes: model.likes,
            author: model.author,
            lastModified: model.lastModified,
          });
          count++;
          if (count >= limit) break;
        }

        return {
          content: [{ type: 'text', text: JSON.stringify({ models }, null, 2) }],
        };
      }

      case 'get_model_info': {
        const modelId = args?.modelId as string;
        const info = await hub.modelInfo({
          name: modelId,
          credentials: { accessToken: config.token },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(info, null, 2) }],
        };
      }

      case 'search_datasets': {
        const datasets: Array<{ id: string; downloads?: number; likes?: number; author?: string; lastModified?: string }> = [];
        const iterator = hub.listDatasets({
          search: { query: args?.search as string },
          credentials: { accessToken: config.token },
        });

        let count = 0;
        const limit = (args?.limit as number) || 20;

        for await (const dataset of iterator) {
          datasets.push({
            id: dataset.id,
            downloads: dataset.downloads,
            likes: dataset.likes,
            author: dataset.author,
            lastModified: dataset.lastModified,
          });
          count++;
          if (count >= limit) break;
        }

        return {
          content: [{ type: 'text', text: JSON.stringify({ datasets }, null, 2) }],
        };
      }

      case 'get_dataset_info': {
        const datasetId = args?.datasetId as string;
        const info = await hub.datasetInfo({
          name: datasetId,
          credentials: { accessToken: config.token },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(info, null, 2) }],
        };
      }

      case 'search_spaces': {
        const spaces: Array<{ id: string; likes?: number; author?: string; lastModified?: string }> = [];
        const iterator = hub.listSpaces({
          search: { query: args?.search as string },
          credentials: { accessToken: config.token },
        });

        let count = 0;
        const limit = (args?.limit as number) || 20;

        for await (const space of iterator) {
          spaces.push({
            id: space.id,
            likes: space.likes,
            author: space.author,
            lastModified: space.lastModified,
          });
          count++;
          if (count >= limit) break;
        }

        return {
          content: [{ type: 'text', text: JSON.stringify({ spaces }, null, 2) }],
        };
      }

      case 'list_model_files': {
        const modelId = args?.modelId as string;
        const revision = (args?.revision as string) || 'main';

        const files: Array<{ path: string; size?: number }> = [];
        const iterator = hub.listFiles({
          repo: modelId,
          revision,
          credentials: { accessToken: config.token },
        });

        for await (const file of iterator) {
          files.push({ path: file.path, size: file.size });
        }

        return {
          content: [{ type: 'text', text: JSON.stringify({ files }, null, 2) }],
        };
      }

      case 'text_generation': {
        const result = await hf.textGeneration({
          model: (args?.model as string) || 'mistralai/Mistral-7B-Instruct-v0.2',
          inputs: args?.prompt as string,
          parameters: {
            max_new_tokens: (args?.maxNewTokens as number) || 256,
            temperature: (args?.temperature as number) || 0.7,
            top_p: (args?.topP as number) || 0.95,
            do_sample: args?.doSample !== false,
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'text_classification': {
        const result = await hf.textClassification({
          model: (args?.model as string) || 'distilbert-base-uncased-finetuned-sst-2-english',
          inputs: args?.text as string,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'question_answering': {
        const result = await hf.questionAnswering({
          model: (args?.model as string) || 'deepset/roberta-base-squad2',
          inputs: {
            question: args?.question as string,
            context: args?.context as string,
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'summarization': {
        const result = await hf.summarization({
          model: (args?.model as string) || 'facebook/bart-large-cnn',
          inputs: args?.text as string,
          parameters: {
            max_length: (args?.maxLength as number) || 130,
            min_length: (args?.minLength as number) || 30,
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'translation': {
        const result = await hf.translation({
          model: args?.model as string,
          inputs: args?.text as string,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'fill_mask': {
        const result = await hf.fillMask({
          model: (args?.model as string) || 'bert-base-uncased',
          inputs: args?.text as string,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'sentence_similarity': {
        const result = await hf.sentenceSimilarity({
          model: (args?.model as string) || 'sentence-transformers/all-MiniLM-L6-v2',
          inputs: {
            source_sentence: args?.source as string,
            sentences: args?.sentences as string[],
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'embeddings': {
        const result = await hf.featureExtraction({
          model: (args?.model as string) || 'sentence-transformers/all-MiniLM-L6-v2',
          inputs: args?.texts as string[],
        });

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  embeddings: result,
                  dimensions: Array.isArray(result[0]) ? result[0].length : null,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'zero_shot_classification': {
        const result = await hf.zeroShotClassification({
          model: (args?.model as string) || 'facebook/bart-large-mnli',
          inputs: args?.text as string,
          parameters: {
            candidate_labels: args?.candidateLabels as string[],
            multi_label: (args?.multiLabel as boolean) || false,
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'conversational': {
        const result = await hf.conversational({
          model: (args?.model as string) || 'microsoft/DialoGPT-medium',
          inputs: {
            text: args?.message as string,
            past_user_inputs: (args?.pastUserInputs as string[]) || [],
            generated_responses: (args?.generatedResponses as string[]) || [],
          },
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'image_classification': {
        const imageBlob = await fetchImageBlob(args?.imageUrl as string);
        const result = await hf.imageClassification({
          model: (args?.model as string) || 'google/vit-base-patch16-224',
          data: imageBlob,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'image_to_text': {
        const imageBlob = await fetchImageBlob(args?.imageUrl as string);
        const result = await hf.imageToText({
          model: (args?.model as string) || 'Salesforce/blip-image-captioning-base',
          data: imageBlob,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      case 'text_to_image': {
        const result = await hf.textToImage({
          model: (args?.model as string) || 'stabilityai/stable-diffusion-2-1',
          inputs: args?.prompt as string,
          parameters: {
            negative_prompt: args?.negativePrompt as string,
            width: (args?.width as number) || 512,
            height: (args?.height as number) || 512,
          },
        });

        // Convert blob to base64
        const buffer = await result.arrayBuffer();
        const base64 = Buffer.from(buffer).toString('base64');

        return {
          content: [
            {
              type: 'text',
              text: JSON.stringify(
                {
                  success: true,
                  format: 'png',
                  base64: base64.substring(0, 100) + '...', // Truncated for display
                  fullBase64Length: base64.length,
                },
                null,
                2
              ),
            },
          ],
        };
      }

      case 'automatic_speech_recognition': {
        const audioResponse = await fetch(args?.audioUrl as string);
        const audioBlob = await audioResponse.blob();

        const result = await hf.automaticSpeechRecognition({
          model: (args?.model as string) || 'openai/whisper-large-v3',
          data: audioBlob,
        });

        return {
          content: [{ type: 'text', text: JSON.stringify(result, null, 2) }],
        };
      }

      default:
        return {
          content: [{ type: 'text', text: `Unknown tool: ${name}` }],
          isError: true,
        };
    }
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error);
    return {
      content: [{ type: 'text', text: `Error: ${errorMessage}` }],
      isError: true,
    };
  }
});

// Start server
async function main() {
  const transport = new StdioServerTransport();
  await server.connect(transport);
  console.error('Hugging Face MCP Server running on stdio');
}

main().catch(console.error);
