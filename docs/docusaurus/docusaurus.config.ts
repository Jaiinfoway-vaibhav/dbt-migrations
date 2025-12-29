import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'Intellibooks Studio',
  tagline: 'AI-Powered Knowledge Management Platform',
  favicon: 'img/favicon.ico',

  url: 'https://docs.intellibooks.io',
  baseUrl: '/',

  organizationName: 'intellibooks',
  projectName: 'intellibooks-studio',

  onBrokenLinks: 'throw',
  onBrokenMarkdownLinks: 'warn',

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  markdown: {
    mermaid: true,
  },

  themes: ['@docusaurus/theme-mermaid'],

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          editUrl: 'https://github.com/intellibooks/intellibooks-studio/tree/main/docs/docusaurus/',
        },
        blog: {
          showReadingTime: true,
          editUrl: 'https://github.com/intellibooks/intellibooks-studio/tree/main/docs/docusaurus/',
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themeConfig: {
    image: 'img/social-card.jpg',
    navbar: {
      title: 'Intellibooks',
      logo: {
        alt: 'Intellibooks Logo',
        src: 'img/logo.svg',
      },
      items: [
        {
          type: 'docSidebar',
          sidebarId: 'tutorialSidebar',
          position: 'left',
          label: 'Documentation',
        },
        {
          to: '/docs/api',
          label: 'API Reference',
          position: 'left',
        },
        {
          to: '/docs/mcp',
          label: 'MCP Servers',
          position: 'left',
        },
        {
          href: 'https://github.com/intellibooks/intellibooks-studio',
          label: 'GitHub',
          position: 'right',
        },
      ],
    },
    footer: {
      style: 'dark',
      links: [
        {
          title: 'Docs',
          items: [
            {
              label: 'Getting Started',
              to: '/docs/intro',
            },
            {
              label: 'Architecture',
              to: '/docs/architecture',
            },
            {
              label: 'API Reference',
              to: '/docs/api',
            },
          ],
        },
        {
          title: 'Features',
          items: [
            {
              label: 'RAG Pipeline',
              to: '/docs/rag',
            },
            {
              label: 'MCP Servers',
              to: '/docs/mcp',
            },
            {
              label: 'Knowledge Graph',
              to: '/docs/knowledge-graph',
            },
          ],
        },
        {
          title: 'More',
          items: [
            {
              label: 'GitHub',
              href: 'https://github.com/intellibooks/intellibooks-studio',
            },
          ],
        },
      ],
      copyright: `Copyright © ${new Date().getFullYear()} Intellibooks Studio.`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['bash', 'python', 'json', 'typescript', 'yaml'],
    },
    mermaid: {
      theme: {light: 'neutral', dark: 'dark'},
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
