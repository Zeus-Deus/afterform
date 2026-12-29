export type QualityTier = 'dormant' | 'lite' | 'balanced' | 'hero';
export const features: Readonly<{cloth: 1; hair: 2; water: 4; tissue: 8; touch: 16; all: 31}>;
export interface BudgetRequest {distance: number; priority?: number; ceiling?: QualityTier; mask?: number}
export interface BudgetPlan {used: number; tiers: QualityTier[]}
export interface FilmInput {
    material?: 'cotton' | 'shell' | 'hair' | 'skin'; inside?: boolean;
    moisture?: number; surface?: number; airSpeed?: number; spray?: number;
}
export interface FilmState {moisture: number; surface: number; massScale: number; adhesion: number; transmission: number}
export interface Core {
    quality(distance: number, ceiling?: QualityTier, mask?: number): {
        tier: QualityTier; stride: number; iterations: number; strands: number; selfCollision: boolean; cost: number;
    };
    assign(actors: readonly BudgetRequest[], limit: number): BudgetPlan;
    plan(actors: readonly BudgetRequest[], targetMs: number, lastCpuMs: number): BudgetPlan;
    reset(): void;
    film(dt: number, input?: FilmInput): FilmState;
}
export function createCore(): Promise<Core>;

export {};
