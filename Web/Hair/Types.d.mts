type Coordinates = readonly number[] | Float32Array | Float64Array;
export interface HairRig {rest: Coordinates; pointsPerGuide: number}
export interface GuideInput {
    rest?: Coordinates;
    quality?: 'hero' | 'balanced' | 'lite' | 'dormant';
    wet?: number; immersed?: number; stiffness?: number; viscosity?: number; group?: number; radius?: number;
    gravity?: Coordinates; wind?: Coordinates; inertia?: Coordinates;
    contacts?: readonly {a: Coordinates; b?: Coordinates; radius: number}[];
}
export interface Hair {
    readonly count: number;
    readonly pointsPerGuide: number;
    sample(index: number, fraction: number): [number, number, number];
    reset(rest?: Coordinates): void;
    step(dt: number, input?: GuideInput, out?: Float32Array): {
        positions: Float32Array; steps: number; contacts: number; collisions: number;
    };
}
export function createHair(config: HairRig): Promise<Hair>;

export {};
