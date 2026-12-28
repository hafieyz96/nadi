// Listens beside the page, so that drawing and hearing do not wait for each other.
importScripts('ear.js');
const ear=new Ear();
onmessage=e=>postMessage(ear.hear(...e.data));
