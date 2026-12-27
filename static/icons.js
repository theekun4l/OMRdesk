const shapes = {
 review: 'M3 8V5a2 2 0 012-2h3m8 0h3a2 2 0 012 2v3m0 8v3a2 2 0 01-2 2h-3m-8 0H5a2 2 0 01-2-2v-3m4-4 3 3 7-7',
 key:'M12 11a5.5 5.5 0 1 1 3 2.7L12 17H9v3H6v1H3v-4zM17 7h.01',
 results:'M3 3v16a2 2 0 0 0 2 2h16M8 16V10m5 6V4m5 12v-5',
 plus:'M5 12h14M12 5v14',
 help:'M22 12a10 10 0 11-20 0 10 10 0 0120 0ZM9 9a3 3 0 115 2.3c-1.2.9-2 1.2-2 2.7m0 3h.01',
 down:'M6 9l6 6 6-6', next:'M9 6l6 6-6 6', back:'M15 6l-6 6 6 6',
 arrow:'M4 12h16m-6-6 6 6-6 6',
 upload:'M12 16V3m-5 5 5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
 download:'M12 3v13m-5-5 5 5 5-5M4 16v3q0 2 2 2h12q2 0 2-2v-3',
 file:'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8zm0 0v6h6M8 12h8m-8 4h6',
 eye:'M2 12Q6 5 12 5t10 7q-4 7-10 7T2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0Z',
 crop:'M6 3v13q0 2 2 2h13M3 6h13q2 0 2 2v13',
 check:'M5 12l4.5 4.5L19 7', x:'M6 6l12 12M18 6 6 18',
 complete:'M22 12a10 10 0 11-20 0 10 10 0 0120 0ZM7 12l3 3 7-7',
 edit:'M13 6l5 5M4 16l12-12a2 2 0 013 0l1 1a2 2 0 010 3L8 20l-5 1z',
 trash:'M3 6h18M9 6V3h6v3m-10 0 1 14q0 1 2 1h8q2 0 2-1l1-14M10 10v7m4-7v7',
 minus:'M5 12h14',
 cloud:'M6 17a5 5 0 0 1-.6-10 7 7 0 0 1 13.3 2 4.5 4.5 0 0 1 .8 8.8M9 17l3 3 5-6',
 zoom:'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0Zm-2 5 6 6M7 10h6M10 7v6',
 layers:'M3 7l9-5 9 5-9 5zM3 12l9 5 9-5M3 17l9 5 9-5',
 more:'M5 12h.1m6.9 0h.1m6.9 0h.1'
}
function icon(name, size=18, stroke=1.8) {
 return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="${stroke}" stroke-linecap="round" stroke-linejoin="round"><path d="${shapes[name]}"/></svg>`
}
