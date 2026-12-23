// Gera os pacotes .mcpb de um clique a partir de site/. Uso: node instalador/montar-pacotes.js
const fs = require('fs'), path = require('path');
const site = path.join(__dirname, '..', 'site');
const {buildPackage, PIECES, EXTRAS} = require(path.join(site, 'build.js'));
const read = f => fs.readFileSync(path.join(site, 'pacote', f), 'utf8');
const pieces = {folder: 'peca_pasta', base: 'peca_banco', server: 'peca_sql', api: 'peca_api', web: 'peca_api'};
const out = path.join(__dirname, 'pacotes');
fs.mkdirSync(out, {recursive: true});
for (const [kind, piece] of Object.entries(pieces)) {
  const extras = Object.fromEntries(EXTRAS.map(e => [e, read(e + '.py')]));
  for (const lang of ['pt', 'en']) {
    const {filename, bytes} = buildPackage(kind, PIECES[kind], lang, {server: read('server.py'), piece: read(piece + '.py'), extras});
    const name = filename.replace('.mcpb', `-${lang}.mcpb`);
    fs.writeFileSync(path.join(out, name), bytes);
    console.log(name, bytes.length);
  }
}
