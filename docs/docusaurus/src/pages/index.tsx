import clsx from 'clsx';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import Heading from '@theme/Heading';
import styles from './index.module.css';

type FeatureItem = {
  title: string;
  Svg: React.ComponentType<React.ComponentProps<'svg'>>;
  description: JSX.Element;
  link?: string;
};

type FeatureSection = {
  title: string;
  subtitle: string;
  features: FeatureItem[];
};

const CoreFeatures: FeatureItem[] = [
  {
    title: 'RAG Pipeline',
    Svg: require('@site/static/img/undraw_file_analysis.svg').default,
    link: '/docs/api/rag-service',
    description: (
      <>
        Multi-format document processing with semantic chunking, vector search
        via pgvector, Redis caching, and reranking for improved relevance.
      </>
    ),
  },
  {
    title: '20+ MCP Integrations',
    Svg: require('@site/static/img/undraw_connected.svg').default,
    link: '/docs/mcp/overview',
    description: (
      <>
        Connect to GitHub, Slack, Jira, Notion, Teams, Google Drive, Neo4j,
        Hugging Face, Kaggle, and more via Model Context Protocol.
      </>
    ),
  },
  {
    title: 'Knowledge Graphs',
    Svg: require('@site/static/img/undraw_knowledge.svg').default,
    link: '/docs/architecture/agent-creation',
    description: (
      <>
        Entity extraction from documents with relationship mapping,
        visual mind map interface, and Neo4j-powered graph storage.
      </>
    ),
  },
];

const AgentFeatures: FeatureItem[] = [
  {
    title: 'Daily Briefing System',
    Svg: require('@site/static/img/undraw_briefing.svg').default,
    link: '/docs/features/daily-briefing',
    description: (
      <>
        Automated intelligence gathering from all connected tools. Cross-tool correlation,
        entity extraction, AI-powered insights, and knowledge graph relationships.
      </>
    ),
  },
  {
    title: 'Dynamic Agent Builder',
    Svg: require('@site/static/img/undraw_agent.svg').default,
    link: '/docs/architecture/agent-creation',
    description: (
      <>
        Create AI agents through natural conversation. Automatic tool selection,
        sub-agent configuration, and intelligent reuse of existing agents.
      </>
    ),
  },
  {
    title: 'Real-time Communication',
    Svg: require('@site/static/img/undraw_realtime.svg').default,
    link: '/docs/api/websocket',
    description: (
      <>
        WebSocket-powered streaming for live agent responses, typing indicators,
        and bidirectional communication with instant feedback.
      </>
    ),
  },
];

const PlatformFeatures: FeatureItem[] = [
  {
    title: 'Batch Processing',
    Svg: require('@site/static/img/undraw_automation.svg').default,
    link: '/docs/deployment/production-architecture',
    description: (
      <>
        Apache Airflow integration for scheduled document processing,
        automated cleanup tasks, and distributed job orchestration.
      </>
    ),
  },
  {
    title: 'Observability & Monitoring',
    Svg: require('@site/static/img/undraw_monitoring.svg').default,
    link: '/docs/observability/overview',
    description: (
      <>
        Sentry integration for error tracking and performance monitoring,
        session replay, and comprehensive application insights.
      </>
    ),
  },
  {
    title: 'Production Infrastructure',
    Svg: require('@site/static/img/undraw_infrastructure.svg').default,
    link: '/docs/deployment/production-architecture',
    description: (
      <>
        17 Docker containers with PostgreSQL, Redis, Neo4j, ChromaDB,
        RabbitMQ, Ray for distributed compute, and more.
      </>
    ),
  },
];

const FeatureSections: FeatureSection[] = [
  {
    title: 'Core Capabilities',
    subtitle: 'Powerful AI-driven document intelligence and knowledge management',
    features: CoreFeatures,
  },
  {
    title: 'Agent & Automation',
    subtitle: 'Build intelligent agents and automate complex workflows',
    features: AgentFeatures,
  },
  {
    title: 'Platform & DevOps',
    subtitle: 'Enterprise-ready infrastructure with built-in observability',
    features: PlatformFeatures,
  },
];

function Feature({ title, Svg, description, link }: FeatureItem) {
  const content = (
    <div className={clsx(styles.featureCard, link && styles.featureCardClickable)}>
      <div className="text--center">
        <Svg className={styles.featureSvg} role="img" />
      </div>
      <div className="text--center padding-horiz--md">
        <Heading as="h3">{title}</Heading>
        <p>{description}</p>
      </div>
    </div>
  );

  return (
    <div className={clsx('col col--4')}>
      {link ? <Link to={link} className={styles.featureLink}>{content}</Link> : content}
    </div>
  );
}

function FeatureSectionComponent({ title, subtitle, features }: FeatureSection) {
  return (
    <section className={styles.featureSection}>
      <div className="container">
        <div className={styles.sectionHeader}>
          <Heading as="h2" className={styles.sectionTitle}>{title}</Heading>
          <p className={styles.sectionSubtitle}>{subtitle}</p>
        </div>
        <div className="row">
          {features.map((props, idx) => (
            <Feature key={idx} {...props} />
          ))}
        </div>
      </div>
    </section>
  );
}

function HomepageHeader() {
  const { siteConfig } = useDocusaurusContext();
  return (
    <header className={clsx('hero hero--primary', styles.heroBanner)}>
      <div className="container">
        <Heading as="h1" className="hero__title">
          {siteConfig.title}
        </Heading>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <div className={styles.buttons}>
          <Link className="button button--secondary button--lg" to="/docs/intro">
            Get Started
          </Link>
          <Link
            className="button button--outline button--secondary button--lg"
            to="/docs/architecture/agent-creation"
            style={{ marginLeft: '1rem' }}
          >
            Build an Agent
          </Link>
        </div>
      </div>
    </header>
  );
}

function HomepageFeatures(): JSX.Element {
  return (
    <main>
      {FeatureSections.map((section, idx) => (
        <FeatureSectionComponent key={idx} {...section} />
      ))}
    </main>
  );
}

export default function Home(): JSX.Element {
  const { siteConfig } = useDocusaurusContext();
  return (
    <Layout
      title={`${siteConfig.title}`}
      description="AI-powered knowledge management platform with RAG, MCP integrations, knowledge graphs, dynamic agent builder, and enterprise infrastructure"
    >
      <HomepageHeader />
      <HomepageFeatures />
    </Layout>
  );
}
