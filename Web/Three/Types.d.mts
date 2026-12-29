import type {CoordinateFrame} from './AfterformRender.mjs';
// A game can use a skeleton or morph binding without installing the Motion solver.
type Side = 'left' | 'right';
type Joint = 'pelvis' | 'spine' | 'chest' | 'head' |
    `${Side}${'Hip' | 'Knee' | 'Ankle' | 'Shoulder' | 'Elbow' | 'Hand'}`;
type Point = [number, number, number];
type RestRig = Record<Joint | `${Side}${'Heel' | 'Toe'}`, Point> &
    (Record<`${Side}Ball`, Point> | {leftBall?: never; rightBall?: never});
type Transform = {position:Point; rotation:[number,number,number,number]};
type Joints = Record<Joint,Transform> & Partial<Record<`${Side}Ball`,Transform>>;
// Structural signatures keep three an optional peer, not an installed dependency.
type Node = {traverse(callback:(item:any)=>void):void};
export interface SkeletonBinding {
    readonly rig:RestRig;
    apply(pose:{joints:Joints},weight?:number):void;
    restore():void;
}
export function bindSkeleton(root:Node, options?: {frame?:CoordinateFrame; bones?:Record<string,string|Node|null>;
    floorY?:number;heelLength?:number;toeLength?:number}):SkeletonBinding;
export interface MorphBinding {
    has(name:string):boolean;
    apply(values: Readonly<Record<string,number>>):void;
    restore():void;
}
export function bindMorphs(root:Node, options?:{names?:Record<string,string>;required?:readonly string[]}):MorphBinding;
export function updateGeometry(geometry:{getAttribute(name:string):unknown;computeVertexNormals():void;computeBoundingBox():void;computeBoundingSphere():void},
    positions:readonly number[]|Float32Array|Float64Array, options?:{frame?: CoordinateFrame; owners?:ArrayLike<number>; normals?:boolean; bounds?:boolean}):void;

export {};
