type V3 = readonly [number, number, number] | Float32Array | Float64Array;
type Stream = readonly number[] | Float32Array | Float64Array | Uint8Array | Int8Array | Uint16Array | Uint32Array;
export interface ClothMesh {
  positions: Stream;
  indices: Stream;
  normals?: Stream;
  pins?: Stream;
  leashes?: Stream;
  gaps?: Stream;
  regions?: Stream;
  uv?: Stream;
  stitches?: Stream;
}
export interface ClothSettings {
  closure?: 'zipper' | 'tie' | 'tear';
  cordRow?: number;
  breakDistance?: number;
  releaseTravel?: number;
  opening?: number;
  material?: 'cotton' | 'shell';
  stretch?: number;
  bend?: number;
  follow?: number;
  drag?: number;
  clearance?: number;
  thickness?: number;
}
export interface ClothPose {
  /** Column-major 4x4 rest-to-current joint matrices, translation in metres. */
  palette?: Stream;
  guides?: Stream;
  normals?: Stream;
  skin?: Stream;
  pins?: Stream;
  leashes?: Stream;
  regions?: Stream;
}
export interface ClothCapsule { a: V3; b?: V3; radius: number }
export interface ClothInput extends ClothPose {
  grabs?: readonly { vertex: number; target: V3; amount?: number }[];
  contacts?: readonly ClothCapsule[];
  pressure?: { outward: V3; depth: number } & (
    { tips: readonly ClothCapsule[]; hand?: never } |
    { hand: { center: V3; across: V3; open?: number }; tips?: never }
  );
  zipper?: number | V3;
  tear?: { row: number; axis: V3; span: number; lift?: number };
  cord?: { side: 0 | 1; target: V3 };
  pull?: number;
  waterline?: number | Stream;
  wetness?: number | Stream;
  airSpeed?: number;
  soaked?: boolean;
  gravity?: V3;
  wind?: V3;
  inertia?: V3;
  quality?: 'lite' | 'balanced' | 'hero';
}
export interface ClothFrame {
  readonly drawPositions: Float32Array;
  readonly drawNormals: Float32Array;
  readonly drawWetness: Float32Array;
  readonly positions: Float32Array;
  readonly normals: Float32Array;
  readonly velocities: Float32Array;
  readonly reactions: Float32Array;
  readonly pressureDepth: number;
  readonly separations: number;
  readonly damage: Float32Array;
  readonly closed: Float32Array;
  readonly cords: Float32Array;
  readonly engaged: number;
  readonly aperture: number;
  readonly tearRow: number;
  readonly held: -1 | 0 | 1;
  readonly travel: number;
  readonly tension: number;
  readonly wetness: Float32Array;
  readonly immersion: Float32Array;
  readonly mass: Float32Array;
  readonly meanWetness: number;
  readonly steps: number;
}
export interface Cloth {
  readonly vertexCount: number;
  readonly indices: Uint32Array;
  readonly stitches: Uint32Array;
  readonly drawIndices: Uint32Array;
  readonly drawUV: Float32Array;
  readonly owners: Uint32Array;
  readonly bones: readonly string[];
  readonly joints: Uint8Array;
  readonly weights: Float32Array;
  readonly rest: Float32Array;
  readonly uv: Float32Array;
  readonly closure: 'zipper' | 'tear' | 'tie';
  seamFrame(row: number): {
    center: [number, number, number]; normal: [number, number, number];
    across: [number, number, number]; along: [number, number, number];
  };
  fastener(): [number, number, number] | null;
  zipFraction(hand: V3): number;
  frame(): ClothFrame;
  rebase(pose?: ClothPose, out?: ClothFrame): ClothFrame;
  pick(eye: V3, direction: V3): { vertex: number; position: [number, number, number]; distance: number } | null;
  step(dt: number, input?: ClothInput, out?: ClothFrame): ClothFrame;
  reset(out?: ClothFrame): ClothFrame;
}
export type ClothOptions = ClothSettings & (ClothMesh | { pattern: Uint8Array; corners?: Uint8Array });
export function createCloth(options: ClothOptions): Promise<Cloth>;

export {};
