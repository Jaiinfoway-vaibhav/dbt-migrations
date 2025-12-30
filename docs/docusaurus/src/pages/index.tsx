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
};

const FeatureList: FeatureItem[] = [
  {
    title: 'RAG Pipeline',
    Svg: require('@site/static/img/undraw_file_analysis.svg').default,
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
    description: (
      <>
        Entity extraction from documents with relationship mapping,
        visual mind map interface, and Neo4j-powered graph storage.
      </>
    ),
  },
];

function Feature({title, Svg, description}: FeatureItem) {
  return (
    <div className={clsx('col col--4')}>
      <div className="text--center">
        <Svg className={styles.featureSvg} role="img" />
      </div>
      <div className="text--center padding-horiz--md">
        <Heading as="h3">{title}</Heading>
        <p>{description}</p>
      </div>
    </div>
  );
}

function HomepageHeader() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <header className={clsx('hero hero--primary', styles.heroBanner)}>
      <div className="container">
        <Heading as="h1" className="hero__title">
          {siteConfig.title}
        </Heading>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <div className={styles.buttons}>
          <Link
            className="button button--secondary button--lg"
            to="/docs/intro">
            Get Started
          </Link>
        </div>
      </div>
    </header>
  );
}

function HomepageFeatures(): JSX.Element {
  return (
    <section className={styles.features}>
      <div className="container">
        <div className="row">
          {FeatureList.map((props, idx) => (
            <Feature key={idx} {...props} />
          ))}
        </div>
      </div>
    </section>
  );
}

export default function Home(): JSX.Element {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title={`${siteConfig.title}`}
      description="AI-powered knowledge management platform with RAG, MCP integrations, and knowledge graphs">
      <HomepageHeader />
      <main>
        <HomepageFeatures />
      </main>
    </Layout>
  );
}
