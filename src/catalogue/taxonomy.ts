export const subjects = {
  mathematics: "Mathematics",
  physics: "Physics",
  chemistry: "Chemistry",
  biology: "Biology",
  "social-science": "Social Science",
  english: "English",
  malayalam: "Malayalam",
  hindi: "Hindi",
  "information-technology": "Information Technology",
  "computer-science": "Computer Science",
  accountancy: "Accountancy",
  "business-studies": "Business Studies",
  economics: "Economics",
  "computer-application": "Computer Application",
  history: "History",
  "political-science": "Political Science",
  sociology: "Sociology",
  geography: "Geography",
  psychology: "Psychology",
};
export type Subject = keyof typeof subjects;
export const aliases: Partial<Record<Subject, string>> = {
  mathematics: "math maths",
  "computer-application": "ca computer applications",
  "computer-science": "cs",
  "information-technology": "it",
  "business-studies": "bst",
  accountancy: "accounts",
  "political-science": "politics",
};
export const exams = {
  onam: "First term / Onam",
  christmas: "Second term / Christmas",
  model: "Model examination",
  annual: "Annual / Public",
  improvement: "Improvement",
  say: "SAY",
};
export const streams = {
  science: "Science",
  commerce: "Commerce",
  humanities: "Humanities",
};
export const media = { english: "English", malayalam: "Malayalam" };
export const types = {
  paper: "Question paper",
  "answer-key": "Answer key",
  notes: "Study notes",
  solution: "Teacher solution",
  revision: "Revision material",
  model: "Model paper",
};
export type Stream = keyof typeof streams;
type GradeConfig = {
  name: string;
  grade: number;
  common: Subject[];
  groups: Partial<Record<Stream, Subject[]>>;
  exams: (keyof typeof exams)[];
};
const higher: GradeConfig["groups"] = {
  science: [
    "physics",
    "chemistry",
    "mathematics",
    "biology",
    "computer-science",
  ],
  commerce: [
    "accountancy",
    "business-studies",
    "economics",
    "computer-application",
    "mathematics",
  ],
  humanities: [
    "history",
    "political-science",
    "economics",
    "sociology",
    "geography",
    "psychology",
  ],
};
const languages: Subject[] = ["english", "malayalam", "hindi"];
const regular: GradeConfig["exams"] = ["onam", "christmas", "model", "annual"];
export const grades = {
  sslc: {
    name: "SSLC",
    grade: 10,
    common: [
      "mathematics",
      "physics",
      "chemistry",
      "biology",
      "social-science",
      ...languages,
      "information-technology",
    ],
    groups: {},
    exams: regular,
  },
  "plus-one": {
    name: "Plus One",
    grade: 11,
    common: languages,
    groups: higher,
    exams: [...regular, "improvement"],
  },
  "plus-two": {
    name: "Plus Two",
    grade: 12,
    common: languages,
    groups: higher,
    exams: [...regular, "say"],
  },
} satisfies Record<string, GradeConfig>;
export type Grade = keyof typeof grades;
export const boards = {
  kerala: {
    name: "Kerala State Syllabus",
    classes: Object.keys(grades) as Grade[],
    firstYear: 2017,
  },
};
export type Board = keyof typeof boards;
export const defaultBoard: Board = "kerala";
export const config = (id: Grade): GradeConfig => grades[id];
export function options(board: Board, grade?: Grade, stream?: Stream) {
  const ids = grade ? [grade] : boards[board].classes;
  const list = ids.map(config);
  return {
    streams: grade ? (Object.keys(config(grade).groups) as Stream[]) : [],
    subjects: [
      ...new Set(
        list.flatMap((g) => [
          ...g.common,
          ...(stream
            ? (g.groups[stream] ?? [])
            : Object.values(g.groups).flat()),
        ]),
      ),
    ],
    exams: [...new Set(list.flatMap((g) => g.exams))],
  };
}
