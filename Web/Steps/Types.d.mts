import type {MotionOptions, MotionInput, MotionPose} from './AfterformMotion.mjs';
import type {CoordinateFrame} from './AfterformRender.mjs';
// A structural query keeps the Environment layer optional for dry-land games.
interface FootstepWater {
    sample(x:number, y:number, z:number): {kind:'unknown'|'dry'|'volume'} |
        {kind:'column'; surfaceM:number; depthM:number};
}

type Point = [number, number, number];
export interface FootstepFrame {
    follow:Point;
    pose:MotionPose;
    rebased:boolean;
    landings:{side:'left'|'right'; point:Point; world:Point}[];
    impacts(water:FootstepWater):{point:Point; strength:number; radius:number}[]|null;
}
export interface Footsteps {
    readonly frame:CoordinateFrame;
    step(dt:number, input:{floor:readonly [number,number,number]|Float32Array|Float64Array; yaw?:number;
        walk?: MotionInput['walk']}):FootstepFrame;
    reset():void;
}
export function createFootsteps(options?:Pick<MotionOptions,'rig'|'style'|'seed'> & {
    frame?:CoordinateFrame;
    floorAt?:(x:number,z:number)=>number;
}):Promise<Footsteps>;

export {};
