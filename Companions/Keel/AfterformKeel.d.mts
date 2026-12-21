// Local metres, metres per second, seconds. Z up. Input tuples need not be mutable.
export const queryVersion: 1;
export type XYZ = readonly [number, number, number];
export type WakeMethod = 'off' | 'rings' | 'grid';
export type Unknown = {kind: 'unknown'};
export type Dry = {kind: 'dry'};
export type WaterInput = Unknown | Dry |
    {kind:'column'; surfaceM:number; depthM:number; normal?:XYZ; velocityMS?:XYZ; aeration?:number} |
    {kind:'volume'; headM:number; velocityMS?:XYZ};
/** Must be a synchronous, side-effect-free read of a single position and time. */
export type WaterSource = (x:number, y:number, z:number, seconds:number) => WaterInput;
export type KnownWater = (Dry & {inside:false}) |
    {kind:'volume'; headM:number; inside:boolean; pressurePa:number; velocityMS:XYZ} |
    {kind:'column'; surfaceM:number; depthM:number; immersionM:number; pressurePa:number;
     normal:XYZ; velocityMS:XYZ; aeration:number; inside:boolean};
export type WaterSample = KnownWater | (Unknown & {inside:false});
export interface Load {
    forceN:XYZ; torqueNm:XYZ; displacedM3:number;
}
export type PontoonLoad = KnownWater & Load & {immersed:number};
export interface Pontoon { armM:XYZ; radiusM:number; }
export interface BodyMotion { velocityMS?:XYZ; omegaRadS?:XYZ; wake?:boolean; }
export interface Keel {
    readonly wakes:WakeMethod;
    readonly active:boolean;
    readonly densityKgM3:number;
    readonly timeS:number;
    /** Clear the disturbance, not the clock or provider. */
    clear():void;
    /** Refuses to discard a live wake unless explicitly asked. */
    setWakes(method:WakeMethod, options?:{discard?:boolean}):boolean;
    /** Explicit 60 Hz owner. Uniform horizontal wake drift, not a velocity override for body loads. */
    step(count?:number, driftMS?:readonly [number,number]):number;
    /** Test 1–32 positions first. False on unknown coverage; old provider remains. */
    replace(next:WaterSource, points:readonly XYZ[]):boolean;
    /** A local disturbance. Radius is 0.12–1 metre; defaults to 0.15. */
    splash(x:number,y:number,strength?:number,radiusM?:number):boolean;
    sample(x:number,y:number,z?:number,options?:{wake?:boolean}):WaterSample;
    /** Returns null on missing coverage, not a fictitious dry load. */
    sphere(x:number,y:number,z:number,radiusM:number,options?:{wake?:boolean;velocityMS?:XYZ}):PontoonLoad|null;
    /** World-oriented offset arms; result torque is about centreM. Add weight separately. */
    hull(centreM:XYZ,points:readonly Pontoon[],options?:BodyMotion):(Load & {probes:PontoonLoad[]})|null;
}
export function createKeel(options:{source:WaterSource;wakes?:WakeMethod;densityKgM3?:number}):Promise<Keel>;
