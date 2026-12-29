type Numbers = readonly number[] | Float32Array | Float64Array;
type XYZ = [number, number, number];
type XYZW = [number, number, number, number];
export interface CoordinateFrame {
    readonly unitsPerMetre: number;
    toSimulation(p: Numbers): XYZ;
    toWorld(p: Numbers): XYZ;
    direction(p: Numbers): XYZ;
    inverseDirection(p: Numbers): XYZ;
    heading(yaw: number): number;
    toWorldRotation(q: Numbers): XYZW;
    toSimulationRotation(q: Numbers): XYZW;
    positions(src: Numbers, dst?: Float32Array, owners?: ArrayLike<number>): Float32Array;
    positions(src: Numbers, dst: Float64Array, owners?: ArrayLike<number>): Float64Array;
}
export function createFrame(options?: {origin?: Numbers; unitsPerMetre?: number}): CoordinateFrame;
export interface WaterTexture<Texture> {
    readonly width: number; readonly height: number; readonly cellM: number;
    readonly texture: Texture | null;
    update(centre: Numbers): Texture;
    dispose(): void;
}
// Do not require lib.dom in workers, server builds or games which use a structural GL type.
interface GridOptions { width?: number; height?: number; cellM?: number; wake?: boolean }
interface FieldSource {
    field(options:{origin:[number,number];width:number;height:number;cellM:number;wake:boolean}, out:Float32Array):Float32Array;
}
export function createWaterTexture<Texture>(gl: {createTexture(): Texture|null; texStorage2D: Function},
    world: FieldSource, options?: GridOptions): WaterTexture<Texture>;
export function createWebGPUWaterTexture<Texture>(device: {createTexture(descriptor:any):Texture; queue:{writeTexture:Function}},
    world: FieldSource, options?: GridOptions): WaterTexture<Texture>;

/** Optional joints may be absent. Each requested name is checked against the rig at binding. */
export function createPalette(bones: readonly string[], rig: Readonly<Partial<Record<string, Numbers>>>,
    options?: {names?: Record<string, string>; forward?: 'x' | 'y'}):
    (pose: {joints: Readonly<Record<string, {position:Numbers; rotation:Numbers}>>}, out?: Float32Array) => Float32Array;

export {};
