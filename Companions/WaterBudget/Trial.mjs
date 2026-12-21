// The offline builder puts the unmodified Web module and policy before this module body.
try {
    if (apiVersion !== 1) throw Error('Incompatible water API.');
    const rows = await measure(createShoal, {
        onProgress: ({detail, completed, total}) => self.postMessage({detail, completed, total})
    });
    self.postMessage({rows});
} catch (error) {
    self.postMessage({error: error.message || 'The test could not finish.'});
}
