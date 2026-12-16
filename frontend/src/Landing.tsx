import { useEffect, useState } from 'react';
import { sortedEntries } from './format';
import { loadPrecalculated, type Precalculated } from './precalculated';
import { formatQuantity } from './units';

const DOCS = 'https://rama-scene.readthedocs.io/en/latest';
const EXAMPLE_ROWS = 5;

const QUESTIONS = [
  {
    title: 'Footprint',
    text: 'How large is the environmental or economic footprint of a product group that a country consumes?',
  },
  {
    title: 'Contributions',
    text: 'Which sectors along the supply chain cause that footprint, and in which regions?',
  },
  {
    title: 'Direct impacts',
    text: 'Where in the world does a sector produce, and how large are its direct impacts in each region?',
  },
  {
    title: 'Scenarios',
    text: 'What changes when final demand or production technology changes? Compare the scenario with the baseline.',
  },
];

const FACTS = [
  { value: '163', label: 'industries, including recycling and waste treatment' },
  { value: '49', label: 'countries and rest-of-world regions' },
  { value: '2015–2024', label: 'years of EXIOBASE 3.11.2 data' },
  { value: 'NUTS2', label: 'regional view for supported countries' },
];

const STEPS = [
  { title: 'Choose', text: 'Select a product group, a country, an indicator and a year.' },
  { title: 'Run', text: 'The server calculates the results. Most analyses finish in a few seconds.' },
  { title: 'Model', text: 'Add changes to demand or technology, apply them, and compare with the baseline.' },
];

function Example({ data }: { data: Precalculated }) {
  const { context, results } = data;
  const unit = results.footprintAll.unit[context.indicator] ?? '';
  const rows = sortedEntries(results.footprintAll.rawResultData).slice(0, EXAMPLE_ROWS);
  const largest = rows[0]?.[1] ?? 0;
  const own = results.footprintCountry.rawResultData[context.country];

  return (
    <figure className="landing-example" aria-label="Example result">
      <figcaption>
        <span className="landing-kicker">Example result · {context.year}</span>
        <strong>{context.indicator}</strong>
        <span className="muted small">{context.sector}</span>
      </figcaption>
      {own !== undefined && (
        <p className="landing-example-total">
          <span className="muted small">Footprint of consumption in {context.country}</span>
          <span className="landing-example-value">{formatQuantity(own, unit)}</span>
        </p>
      )}
      <p className="muted small">Largest footprints by region</p>
      <ol className="landing-bars">
        {rows.map(([region, value]) => (
          <li key={region}>
            <span className="landing-bar-label">{region}</span>
            <span className="landing-bar-track" aria-hidden="true">
              <span className="landing-bar-fill" style={{ width: `${largest > 0 ? (value / largest) * 100 : 0}%` }} />
            </span>
            <span className="landing-bar-value">{formatQuantity(value, unit)}</span>
          </li>
        ))}
      </ol>
      <a className="landing-link" href="#analysis">Open this analysis →</a>
    </figure>
  );
}

export default function Landing() {
  const [example, setExample] = useState<Precalculated | null>(null);

  useEffect(() => {
    let active = true;
    loadPrecalculated().then((data) => { if (active) setExample(data); });
    return () => { active = false; };
  }, []);

  return (
    <main className="landing" id="home">
      <section className="landing-hero">
        <div className="landing-hero-text">
          <span className="landing-kicker">Circular economy scenario analysis</span>
          <h1>See the global supply chain behind what we consume</h1>
          <p className="landing-lead">
            RaMa-Scene is a free web tool for environmentally extended input-output (EEIO) analysis. Find the
            footprint of a product group, see which sectors and regions cause it, and test circular economy
            scenarios.
          </p>
          <div className="landing-actions">
            <a className="landing-cta" href="#analysis">Start an analysis</a>
            <a className="landing-secondary" href={DOCS} target="_blank" rel="noopener noreferrer">Read the documentation</a>
          </div>
          <p className="muted small">No account is necessary. The tool opens with a precalculated example.</p>
        </div>
        {example && <Example data={example} />}
      </section>

      <section className="landing-section" aria-labelledby="landing-questions">
        <h2 id="landing-questions">What you can find out</h2>
        <div className="landing-grid">
          {QUESTIONS.map((q) => (
            <article className="landing-card" key={q.title}>
              <h3>{q.title}</h3>
              <p>{q.text}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="landing-section" aria-labelledby="landing-data">
        <h2 id="landing-data">The data</h2>
        <dl className="landing-facts">
          {FACTS.map((f) => (
            <div key={f.label}>
              <dt>{f.value}</dt>
              <dd>{f.label}</dd>
            </div>
          ))}
        </dl>
        <p className="muted small">
          Indicators cover greenhouse gases, value added, employment, materials, energy, land, water, nutrients and
          deforestation. The 2024 values are a now-cast. Land use and deforestation are not available for 2024.
        </p>
      </section>

      <section className="landing-section" aria-labelledby="landing-steps">
        <h2 id="landing-steps">How it works</h2>
        <ol className="landing-steps">
          {STEPS.map((s, i) => (
            <li key={s.title}>
              <span className="landing-step-number" aria-hidden="true">{i + 1}</span>
              <div>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </section>

      <footer className="landing-footer">
        <p>
          RaMa-Scene started as an EIT Raw Materials project. Leiden University (CML), TU Delft, Fraunhofer IBP and
          VITO developed it. <a href="#about">Read more about the project</a>.
        </p>
        <p className="muted small">The source code is open under the GPL-3.0 licence.</p>
      </footer>
    </main>
  );
}
