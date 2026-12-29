export type Capability = 'contact' | 'tissue' | 'guides' | 'fasteners' | 'materials' | 'water';
export interface ExtensionDescriptor {
    readonly id: string; readonly version: number;
    readonly capabilities: readonly Capability[]; readonly providers: readonly string[];
}
export interface ExtensionProvider {
    descriptor: ExtensionDescriptor;
    canAdvance(seconds: number): boolean;
    advance(seconds: number): undefined;
    reset(): undefined;
}
export interface Extensions {
    list(): ExtensionDescriptor[];
    has(id: string): boolean;
    register(provider: ExtensionProvider): boolean;
    unregister(provider: ExtensionProvider): boolean;
    step(dt: number): boolean;
    reset(): boolean;
}
export interface SimulationClock {
    readonly tick: number; readonly timeS: number; readonly dt: number;
    reset(): void;
    advance(elapsedSeconds: number, run: (dt: number, tick: number) => boolean | void): {
        steps: number; blocked: boolean; dropped: number; alpha: number;
    };
}
export function createExtensions(): Extensions;
export function createClock(options?: {hz?: number; maxSteps?: number}): SimulationClock;

export {};
