const sections = [
  {
    id: 'open',
    title: 'Open',
    items: [
      'Confirm the deployed health check',
      'Provision the single account',
    ],
  },
  {
    id: 'done',
    title: 'Done',
    items: ['Same-origin application scaffold'],
  },
];

function App() {
  return (
    <main className="shell" aria-labelledby="page-title">
      <section className="intro">
        <p className="eyebrow">Simple To-Do List</p>
        <h1 id="page-title">Personal task tracker</h1>
        <p>
          The production API and this React shell share one origin. Task and
          session features will attach to the same <code>/api</code> path.
        </p>
      </section>

      <section className="task-board" aria-label="Task preview">
        {sections.map((section) => (
          <article className="task-section" key={section.id}>
            <header>
              <h2>{section.title}</h2>
              <span>{section.items.length}</span>
            </header>
            <ul>
              {section.items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </article>
        ))}
      </section>
    </main>
  );
}

export default App;
