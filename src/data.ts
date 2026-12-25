export const pages = [
  [
    "/",
    "Home",
    "Prepare for Kerala SSLC, Plus One and Plus Two exams with Ananthu Study. Explore our plans for past papers and revision materials.",
  ],
  [
    "/question-papers",
    "Question Papers",
    "Past papers will be organised by class, subject and exam year.",
  ],
  [
    "/resources",
    "Study Resources",
    "Four types of materials are in preparation for Kerala Classes 10–12.",
  ],
  [
    "/about",
    "About",
    "Ananthu Study aims to make exam preparation simpler for students across Kerala.",
  ],
  [
    "/contact",
    "Contact",
    "We’re preparing a contact channel for students, parents and teachers.",
  ],
] as const;
export const classes = [
  [
    "SSLC",
    "Kerala Secondary School Leaving Certificate",
    "SSLC public examination",
  ],
  [
    "Plus One",
    "First-year Higher Secondary examination",
    "First-year Higher Secondary",
  ],
  [
    "Plus Two",
    "Second-year Higher Secondary examination",
    "Second-year Higher Secondary",
  ],
];
export const origin = process.env.SITE_URL
  ? new URL(process.env.SITE_URL).origin
  : undefined;
export function meta(index: number) {
  const [path, label, description] = pages[index];
  const title = index
    ? label + " | Ananthu Study"
    : "Ananthu Study | Kerala Exam Preparation";
  const url = origin ? new URL(path, origin).href : undefined;
  return {
    title,
    description,
    alternates: url ? { canonical: url } : undefined,
    openGraph: {
      title,
      description,
      url,
      siteName: "Ananthu Study",
      type: "website",
    },
  };
}
