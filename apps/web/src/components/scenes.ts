import type { Part, Scene, Solid, Vec3 } from "@resana/ui/iso/engine";
import { bars, block, bubble, coins, keys, papers, person, scene, screen, shield, tiles } from "@resana/ui/iso/kit";

/** Separ's isometric scenes. Every section shows what is done there. */

/** A balance: a foot, a post, a beam and two pans, each pan its own key. */
const balance = ([x, y, z]: Vec3, h = 78): Solid[] => [
  block([x + 32, y, z], [30, 30, 6], { round: true, tone: "accent" }),
  block([x + 44, y + 12, z + 6], [6, 6, h], { round: true, tone: "tint" }),
  block([x + 4, y + 12, z + h + 6], [86, 6, 6], { cut: "front", r: 3, tone: "accent" }),
  ...[x, x + 64].flatMap((left): Solid[] => [
    block([left + 14, y + 14, z + h - 24], [2, 2, 30], { r: 0, tone: "ink" }),
    block([left, y, z + h - 30], [30, 30, 6], { round: true, tone: "tint", key: true, on: left === x }),
  ]),
];

/** A calculator lying down: a body, a display and keys. */
const calculator = ([x, y, z]: Vec3, on: readonly number[] = []): Solid[] => [
  block([x, y, z], [62, 76, 8], { r: 8, tone: "paper" }),
  block([x + 6, y + 6, z + 8], [50, 14, 4], { r: 3, tone: "accent", marks: [{ line: [[24, 7], [44, 7]], bold: true }] }),
  ...tiles([x + 6, y + 27, z + 8], 4, 4, [9.5, 7.5], { gap: 4, on, height: 4 }),
];

/** A closed book on its side, with a title on the cover. */
const book = ([x, y, z]: Vec3, w: number, d: number, on = false): Solid =>
  block([x, y, z], [w, d, 14], {
    r: 3, tone: "tint", key: true, on,
    marks: [
      { line: [[12, d * 0.35], [w - 14, d * 0.35]], bold: true }, { line: [[12, d * 0.55], [w * 0.6, d * 0.55]] },
      { on: "front", rect: [4, 3, w - 8, 8, 1], fill: "paper" }, { on: "side", rect: [3, 3, d - 6, 8, 1], fill: "paper" },
    ],
  });

/** A standing folder with a tab. */
const folder = ([x, y, z]: Vec3, w: number, h: number, on = false): Solid =>
  block([x, y, z], [w, 7, h], {
    cut: "front", tone: on ? "paper" : "tint", key: true, on,
    poly: [[0, 0], [1, 0], [1, 0.84], [0.46, 0.84], [0.38, 1], [0.04, 1], [0, 0.95]],
    marks: [{ on: "front", line: [[10, h * 0.66], [w * 0.62, h * 0.66]], bold: true }, { on: "front", line: [[10, h * 0.52], [w * 0.45, h * 0.52]] }],
  });

/** A small flag on a pole. */
const pin = ([x, y, z]: Vec3, h: number, on = false): Solid[] => [
  block([x, y, z], [12, 12, 4], { round: true, tone: "accent" }),
  block([x + 4.5, y + 4.5, z + 4], [3, 3, h], { r: 1, tone: "ink" }),
  block([x + 7.5, y + 4.5, z + h - 18], [24, 3, 20], { cut: "front", poly: [[0, 0], [1, 0.5], [0, 1]], tone: "tint", key: true, on }),
];

/** A rubber stamp. */
const stamp = ([x, y, z]: Vec3, on = false): Solid[] => [
  block([x, y, z], [34, 26, 8], { r: 4, tone: "accent" }),
  block([x + 11, y + 7, z + 8], [12, 12, 16], { round: true, tone: "paper" }),
  block([x + 6, y + 2, z + 24], [22, 22, 22], { ball: true, tone: "tint", key: true, on }),
];

const part = (id: string, pinAt: Vec3, solids: readonly Solid[], float?: number): Part => ({ id, pin: pinAt, solids, ...(float ? { float } : {}) });

export const scenes = {
  /** The contract, what it is worth, the law it is weighed against and a lawyer to talk to. */
  home: scene(
    [
      part("contract", [54, 120, 22], [
        ...papers([18, 92, 0], 68, 82, 3, 0),
        ...[0, 1, 2, 3].map((i) => block([26, 122 + i * 12, 14], [i % 2 ? 40 : 52, 7, 4], { r: 2, tone: "tint", key: true, on: i === 1 })),
      ]),
      part("law", [70, 40, 96], balance([18, 26, 0], 84)),
      part("pay", [152, 60, 18], calculator([136, 22, 0], [5, 15])),
      part("lawyer", [168, 146, 48], [
        block([140, 128, 0], [64, 46, 7], { r: 8, tone: "tint" }),
        ...person([148, 138, 7], 1.1, true),
        block([176, 146, 7], [24, 8, 20], { cut: "front", tone: "accent", key: true, poly: [[0, 0], [1, 0], [1, 0.76], [0.7, 0.76], [0.7, 1], [0.3, 1], [0.3, 0.76], [0, 0.76]] }),
      ]),
    ],
    [[[92, 112, 0], [118, 112, 0], [118, 82, 0], [66, 82, 0], [66, 60, 0]], [[92, 152, 0], [138, 152, 0]]],
  ),
  /** Folders in a row; one is being read. */
  cases: scene(
    [
      part("folders", [70, 60, 74], [
        block([20, 24, 0], [98, 100, 5], { r: 8, tone: "paper" }),
        ...[0, 1, 2, 3, 4].map((i) => folder([26, 30 + i * 18, 5], 86, 58 - i * 3, i === 4)),
      ]),
      part("upload", [168, 60, 72], [
        ...screen([142, 34, 0], 64, 74),
        block([160, 43, 18], [28, 3, 32], { cut: "front", tone: "tint", key: true, on: true, poly: [[0.36, 0], [0.64, 0], [0.64, 0.52], [1, 0.52], [0.5, 1], [0, 0.52], [0.36, 0.52]] }),
      ]),
      part("lawyer", [160, 144, 44], [block([136, 118, 0], [66, 52, 6], { r: 8, tone: "tint" }), ...person([142, 132, 6], 1), ...papers([172, 128, 6], 24, 32, 2, 0)]),
    ],
    [[[172, 76, 0], [172, 98, 0], [126, 98, 0]], [[110, 126, 0], [110, 146, 0], [134, 146, 0]]],
  ),
  /** Two offers on a balance, each with its pay. */
  offers: scene(
    [
      part("first", [46, 66, 40], [...papers([16, 40, 0], 58, 60, 2, 3), ...coins([28, 108, 0], 3, 26)]),
      part("balance", [112, 86, 104], balance([66, 72, 0], 92)),
      part("second", [178, 116, 40], [...papers([146, 86, 0], 58, 60, 2, 3), ...coins([160, 154, 0], 6, 26)]),
    ],
    [[[46, 102, 0], [46, 150, 0], [100, 150, 0], [100, 104, 0]], [[174, 84, 0], [174, 52, 0], [122, 52, 0], [122, 70, 0]]],
  ),
  /** A calendar with marked days, a bell and letters from other products. */
  reminders: scene(
    [
      part("calendar", [72, 70, 104], [
        ...screen([26, 44, 0], 100, 100),
        ...keys([35, 53, 12], 5, 4, [13, 13], { gap: 5, on: [7, 13], group: "day" }),
      ]),
      part("bell", [170, 56, 76], [
        block([146, 32, 0], [48, 48, 8], { round: true, tone: "accent" }),
        block([152, 38, 8], [36, 36, 6], { round: true, tone: "tint" }),
        block([156, 42, 14], [28, 28, 34], { round: true, tone: "paper", key: true, on: true }),
        block([163, 49, 46], [14, 14, 14], { ball: true, tone: "accent" }),
      ], 2),
      part("letters", [150, 146, 24], [0, 1, 2].map((i) => block([112 + i * 5, 116 + i * 4, i * 7], [74, 50, 5], {
        r: 4, tone: "paper", key: true, on: i === 2, marks: i === 2 ? [{ line: [[2, 3], [37, 28], [72, 3]], bold: true }] : [],
      }))),
    ],
    [[[168, 82, 0], [168, 112, 0]], [[72, 60, 0], [72, 140, 0], [110, 140, 0]]],
  ),
  /** Clauses under a lens; the risky ones are flagged. */
  review: scene(
    [
      part("clauses", [66, 40, 128], [
        block([20, 34, 0], [94, 8, 124], { cut: "front", r: 6, tone: "paper" }),
        ...[0, 1, 2, 3, 4, 5].map((i) => block([28, 42, 10 + i * 18], [78, 3, 12], {
          cut: "front", r: 3, tone: "tint", key: true, on: i === 2 || i === 4,
          marks: [{ on: "front", line: [[7, 6], [i % 2 ? 50 : 66, 6]], bold: true }],
        })),
        block([42, 64, 56], [44, 6, 44], { cut: "front", round: true, tone: "accent", marks: [{ on: "front", circle: [22, 22, 16], fill: "paper" }] }),
        block([78, 64, 30], [30, 6, 32], { cut: "front", tone: "accent", poly: [[0.78, 0], [1, 0.2], [0.22, 1], [0, 0.8]] }),
      ]),
      part("risks", [172, 50, 68], [...pin([136, 30, 0], 62, true), ...pin([172, 48, 0], 46), ...pin([140, 74, 0], 34)]),
      part("missing", [150, 142, 16], [
        ...papers([128, 112, 0], 66, 62, 2, 0),
        ...[0, 1, 2].map((i) => block([136, 134 + i * 12, 9], [9, 8, 4], { r: 2, tone: "tint", key: true, on: i === 0, marks: [{ line: [[2, 4], [4, 6], [7, 2]], when: "on", bold: true }] })),
      ]),
    ],
    [[[70, 74, 0], [70, 140, 0], [126, 140, 0]], [[116, 50, 0], [134, 50, 0]]],
  ),
  /** Pay in, pay out, and the table of the year behind it. */
  calculators: scene(
    [
      part("pay", [60, 60, 18], calculator([24, 30, 0], [3, 6, 15])),
      part("table", [160, 50, 94], [
        ...bars([112, 34, 0], [26, 40, 54, 70, 88], 14, 5, [4]),
      ]),
      part("saved", [58, 150, 22], [...papers([22, 128, 0], 60, 46, 2, 1)]),
      part("money", [164, 134, 40], [block([116, 106, 0], [92, 66, 6], { r: 8, tone: "tint" }), ...coins([124, 118, 6], 5, 28), ...coins([164, 128, 6], 3, 28)]),
    ],
    [[[88, 70, 0], [100, 70, 0], [100, 136, 0], [114, 136, 0]], [[156, 56, 0], [156, 104, 0]]],
  ),
  /** A question, the books it is answered from and the cited reply. */
  questions: scene(
    [
      part("ask", [62, 46, 88], bubble([22, 36, 8], 84, 70, 2), 2),
      part("law", [160, 56, 48], [book([126, 24, 0], 78, 62), book([130, 28, 14], 70, 56, true), book([128, 26, 28], 72, 58)]),
      part("answer", [84, 134, 74], [
        ...bubble([44, 128, 8], 92, 62, 3, "tint"),
        ...[0, 1, 2].map((i) => block([150 + i * 17, 140, 0], [12, 12, 8 + i * 6], { r: 3, tone: "tint", key: true, on: i === 0 })),
      ], 2),
    ],
    [[[70, 50, 0], [124, 50, 0]], [[164, 88, 0], [164, 112, 0], [92, 112, 0], [92, 126, 0]]],
  ),
  /** A letter being written, the article it rests on, and the envelope it leaves in. */
  letters: scene(
    [
      part("letter", [62, 50, 104], [
        block([20, 34, 0], [88, 8, 108], { cut: "front", r: 6, tone: "paper" }),
        ...[0, 1, 2, 3, 4].map((i) => block([28, 42, 16 + i * 17], [i % 3 ? 72 : 48, 3, 9], { cut: "front", r: 3, tone: "tint", key: true, on: i === 3 })),
        block([88, 54, 6], [7, 7, 54], { r: 2, tone: "accent" }),
        block([88, 54, 60], [7, 7, 10], { r: 2, tone: "tint" }),
      ]),
      part("law", [168, 52, 34], [book([132, 26, 0], 74, 60), book([136, 30, 14], 66, 52, true)]),
      part("send", [142, 142, 30], [0, 1, 2].map((i) => block([96 + i * 6, 112 + i * 4, i * 8], [84, 56, 6], {
        r: 4, tone: "paper", key: true, on: i === 2, marks: i === 2 ? [{ line: [[2, 3], [42, 32], [82, 3]], bold: true }] : [],
      })), 2),
    ],
    [[[66, 46, 0], [66, 140, 0], [94, 140, 0]], [[168, 88, 0], [168, 110, 0]]],
  ),
  /** Checked licences, open times and the meeting. */
  lawyers: scene(
    [
      part("people", [56, 60, 46], [
        block([20, 26, 0], [82, 74, 6], { r: 10, tone: "tint" }),
        ...person([28, 34, 6], 1, true), ...person([66, 34, 6], 1), ...person([47, 68, 6], 1),
      ]),
      part("licence", [160, 40, 84], [...shield([132, 34, 0], 58, 78, true), block([124, 28, 0], [74, 4, 34], { cut: "front", r: 3, tone: "accent" })]),
      part("times", [150, 146, 16], [
        block([112, 98, 0], [94, 76, 6], { r: 8, tone: "paper" }),
        ...tiles([119, 105, 6], 5, 4, [12.5, 12], { gap: 4.5, on: [7], group: "time" }),
      ]),
    ],
    [[[60, 102, 0], [60, 136, 0], [110, 136, 0]]],
  ),
  /** A lawyer's desk: requests on the tray, a shared case behind a lock. */
  desk: scene(
    [
      part("requests", [60, 50, 34], [
        block([20, 28, 0], [84, 68, 4], { r: 6, tone: "accent" }),
        ...[0, 1, 2].map((i) => block([26, 34 + i * 2, 4 + i * 8], [70, 52, 6], {
          r: 4, tone: "paper", key: true, on: i === 2, marks: i === 2 ? [{ line: [[2, 3], [35, 30], [68, 3]], bold: true }] : [],
        })),
      ]),
      part("shared", [166, 60, 76], [
        folder([128, 34, 0], 80, 70),
        folder([128, 48, 0], 80, 62, true),
        block([152, 64, 0], [32, 10, 26], { cut: "front", r: 4, tone: "accent", key: true, marks: [{ on: "front", circle: [16, 15, 3.5], fill: "paper" }, { on: "front", line: [[16, 13], [16, 7]], bold: true }] }),
        block([157, 66, 26], [22, 6, 18], { cut: "front", tone: "ink", poly: [[0, 0], [0.18, 0], [0.18, 0.62], [0.34, 0.8], [0.66, 0.8], [0.82, 0.62], [0.82, 0], [1, 0], [1, 0.7], [0.72, 1], [0.28, 1], [0, 0.7]] }),
      ]),
      part("profile", [94, 146, 46], [
        block([56, 116, 0], [104, 58, 6], { r: 10, tone: "tint" }),
        ...person([66, 132, 6], 1.1, true),
        ...[0, 1, 2].map((i) => block([102, 126 + i * 14, 6], [i === 1 ? 36 : 48, 8, 4], { r: 2, tone: "paper", key: true })),
      ]),
    ],
    [[[62, 98, 0], [62, 114, 0]], [[168, 78, 0], [168, 100, 0], [130, 100, 0], [130, 114, 0]]],
  ),
  /** Two different people must approve before a table or a legal text is used. */
  console: scene(
    [
      part("texts", [62, 60, 34], [book([22, 28, 0], 80, 66), book([26, 32, 14], 72, 58, true)]),
      part("approvals", [160, 60, 50], [
        block([124, 26, 0], [84, 76, 5], { r: 8, tone: "paper" }),
        ...stamp([130, 34, 5], true), ...stamp([168, 62, 5]),
      ]),
      part("tables", [84, 142, 78], [
        ...screen([36, 122, 0], 88, 76),
        ...keys([44, 131, 10], 4, 3, [15, 12], { gap: 4, on: [0, 1, 2, 5] }),
      ]),
      part("lawyers", [172, 146, 40], [...person([146, 134, 0], 1), ...person([178, 134, 0], 1, true)]),
    ],
    [[[104, 62, 0], [122, 62, 0]], [[166, 104, 0], [166, 130, 0]]],
  ),
} satisfies Record<string, Scene>;

export type SceneName = keyof typeof scenes;
