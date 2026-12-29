type Point = readonly [number, number, number] | Float32Array | Float64Array;
type Pair = readonly [number, number];
type Vec = [number, number, number];
export type FlowInput = {kind: 'unknown' | 'dry'} |
    {kind:'column'; surfaceM:number; depthM:number; normal?:Point; velocityMS?:Point; aeration?:number} |
    {kind:'volume'; headM:number; velocityMS?:Point};
export type FlowSource = (x:number,y:number,z:number,seconds:number) => FlowInput;
export type FlowSample = {kind:'unknown' | 'dry'; inside:false} |
    {kind:'column'; inside:boolean; surfaceM:number; depthM:number; normal:Vec; velocityMS:Vec;
        immersionM:number; aeration:number; pressurePa:number} |
    {kind:'volume'; inside:boolean; headM:number; velocityMS:Vec; pressurePa:number};
export interface FlowSection {point:Point; halfWidth:number; depth:number}
export interface EnvironmentOptions {
    origin?:Point; current?:Point; depth?:number; gravity?:number; densityKgM3?:number; viscosity?:number;
    waves?:readonly {direction:Point; amplitude:number; length:number; phase?:number}[];
    river?:{start:FlowSection; end:FlowSection; discharge:number}; source?:FlowSource;
    wakes?:'off'|'rings'|'grid';
    patch?:{side?:number; width?:number; column?:number; damping?:number; foamDecay?:number; limit?:number};
}
export interface FlowStep {
    id?:number; follow?:Point; drift?:Point; teleport?:number;
    motions?:readonly {from:Point; to:Point; radii?:Pair}[];
    impacts?:readonly {point:Point; strength?:number; radius?:number}[];
}
interface Readings {
    readonly timeS:number;
    source(x:number,y:number,z?:number,seconds?:number):FlowSample;
    sample(x:number,y:number,z?:number,options?:{wake?:boolean}):FlowSample;
    sphere(x:number,y:number,z:number,radius:number,options?:{velocityMS?:Point; armM?:Point; drag?:number; wake?:boolean}):
        (FlowSample & {immersed:number; displacedM3:number; forceN:Vec; torqueNm:Vec}) | null;
}
export interface Environment extends Readings {
    readonly active:boolean;
    step(dt:number,batch?:FlowStep):boolean;
    reset():void;
    field(options:{origin:Pair;width:number;height:number;cellM:number;wake?:boolean},out?:Float32Array):Float32Array;
    crossing(points:readonly Point[]):{point:Vec;segment:number}|null;
    contact(from:Point,to:Point,radii:Pair,dt:number,teleport?:number):{point:Vec; velocityMS:Vec; radii:Pair; coupling:number}|null;
    sheet(options:{lip:Point;velocity:Point;width:number;discharge:number;drop:number}):{
        readonly duration:number;
        at(age:number):{position:Vec;velocity:Vec;width:number;thickness:number};
    };
    spray(options:{position:Point;velocity:Point;age:number;wind?:Point;drag?:number}):{position:Vec;velocity:Vec};
}
export function createEnvironment(options?: EnvironmentOptions): Promise<Environment>;
export interface BasinCell {bed:number; height?:number; vx?:number; vy?:number}
interface Edge {height:number; vx?:number; vy?:number}
export interface Shallows extends Readings {
    readonly width:number; readonly height:number; readonly cellM:number; readonly volumeM3:number;
    setCell(i:number,j:number,input:BasinCell|null):void;
    cell(i:number,j:number):Required<BasinCell> & {depth:number;solid:boolean;wet:boolean;recentWet:number;foam:number};
    emit(i:number,j:number,amount?:number):boolean;
    field(out?:Float32Array):Float32Array;
    step(dt:number,drive?:{xMin?:Edge; xMax?:Edge; decay?:number; onset?:number}):{
        advancedS:number;boundaryM3:number;substeps:number;complete:boolean;
    };
}
export function createShallows(options:{width:number;height:number;cellM?:number;gravity?:number;densityKgM3?:number;
    bedDrag?:number;maxSubsteps?:number;terrain?:(x:number,y:number)=>BasinCell|null}):Promise<Shallows>;
export interface LocalWake {
    disturb(from:Point,to:Point,radii:Pair,dt:number):boolean;
    splash(x:number,y:number,strength?:number):void;
    step(dt:number):void;
    sample(x:number,y:number):{surfaceM:number;foam:number};
    reset():void;
}
export function createWake(options?:{level?:number}):Promise<LocalWake>;

export {};
