importScripts('motion.js'+self.location.search);
self.onmessage = async ({data:url}) => {
  try {
    const response = await fetch(url);
    if(!response.ok) throw Error('File not available');
    const result = await Motion.read(response.body, progress=>self.postMessage({progress}));
    self.postMessage(result, result.tracks.map(track=>track.data.buffer));
  } catch {
    self.postMessage({error:true});
  }
};
