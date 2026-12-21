/** Game-facing Shoal API. Local metres and seconds, Z up. No renderer or wall clock. */
export const apiVersion: 1;
export type XYZ = [number, number, number];

export interface ShoalOptions {
    detail?: 'low' | 'medium' | 'high';
    sea?: 'calm' | 'coast';
    marker?: boolean;
    /** Synchronous, once per cell centre. Elevation in metres (±20) or null for a wall. */
    bed?: (x: number, y: number) => number | null;
}

/** A snapshot, not a view into Wasm memory. Check kind before using the surface. */
export type WaterSample =
    | { kind: 'unknown'; inside: false }
    | { kind: 'dry'; inside: false }
    | {
        kind: 'column';
        inside: boolean;
        surfaceM: number;
        depthM: number;
        immersionM: number;
        pressurePa: number;
        normal: XYZ;
        velocityMS: XYZ;
        aeration: number;
    };

export type SphereSample = WaterSample & {
    /** Submerged volume fraction, not depth. */
    immersed: number;
    displacedM3: number;
    /** Water load in newtons. Your game applies weight and solid contacts. */
    forceN: XYZ;
};

export interface Shoal {
    readonly grid: Readonly<{ width: number; height: number; cellM: number; x0: number; y0: number }>;
    readonly timeS: number;
    readonly marker: { x: number; y: number; z: number } | null;
    /** Advance 1–120 ticks at 60 Hz. Call once per world, not once per body. Returns timeS. */
    step(count?: number): number;
    sample(x: number, y: number, z?: number, options?: { wake?: boolean }): WaterSample;
    sphere(x: number, y: number, z: number, radius: number,
           options?: { vx?: number; vy?: number; vz?: number; wake?: boolean }): SphereSample;
    splash(x: number, y: number, strength?: number): boolean;
    drag(x: number, y: number): boolean;
    lift(): void;
}

/** Independent water, clock and pending inputs. The terrain callback is not retained. */
export function createShoal(options?: ShoalOptions): Promise<Shoal>;
