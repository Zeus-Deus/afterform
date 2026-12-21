// Presentation only. The module has no browser clock: a game with its own
// fixed tick should call step() there instead of creating a second owner.
function frameClock() {
    let last=null,bank=0;
    return {
        intervalMS:0,
        reset() { last=null;bank=0;this.intervalMS=0; },
        due(now) {
            this.intervalMS=last===null ? 0 : Math.min(100,Math.max(0,now-last));
            last=now;
            bank=Math.min(6,bank+this.intervalMS*.06);
            // Subtracting fractional rAF timestamps can leave a whole tick a
            // few ulps short (1 then 3 steps at 30 Hz). Keep the signed residual
            // so rounding a boundary never donates a little time every frame.
            const count=Math.max(0,Math.floor(bank+1e-8));
            bank-=count;
            return count;
        }
    };
}
