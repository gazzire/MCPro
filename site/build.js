// Monta o arquivo .mcpb (um zip) no próprio navegador. Nada é enviado a lugar nenhum.
// Também é usado pelos testes, com o Node.
(function (root) {
  const PIECES = {folder: ['listar', 'ler', 'buscar'], base: ['tabelas', 'consultar'],
                  server: ['tabelas', 'consultar'], api: ['api'], web: ['web']};
  const PACKAGE = {folder: ['mcpro-folder', 'MCPro folder', 'peca_pasta'], base: ['mcpro-database', 'MCPro database', 'peca_banco'],
                   server: ['mcpro-server-database', 'MCPro server database', 'peca_sql'], api: ['mcpro-api', 'MCPro API', 'peca_api'],
                   web: ['mcpro-web', 'MCPro website', 'peca_api']};
  const SERVER_DEPS = ['pymysql>=1.1', 'pg8000>=1.31', 'cryptography', 'pymssql>=2.3', 'oracledb>=2.5'];
  const TOOLS = {listar: 'list_files', ler: 'read_file', buscar: 'search_files',
                 tabelas: 'list_tables', consultar: 'query_database', api: 'api_get', web: 'read_page'};
  // Peças e pacotes que só o leitor de pastas usa.
  const EXTRAS = ['peca_ocr', 'peca_imagem', 'peca_audio', 'peca_formatos'];
  const FOLDER_DEPS = ["pypdf>=7.2,<8", "python-docx>=1.2,<2", "pillow>=11", "olefile>=0.47", "striprtf>=0.0.26", "rarfile>=4,<5", "py7zr>=1,<2", "xlrd>=2,<3", "faster-whisper>=1.1", "av>=15,<17", "pypdfium2>=4,<6", "winrt-runtime>=3; sys_platform == 'win32'", "winrt-windows-foundation>=3; sys_platform == 'win32'", "winrt-windows-foundation-collections>=3; sys_platform == 'win32'", "winrt-windows-globalization>=3; sys_platform == 'win32'", "winrt-windows-graphics-imaging>=3; sys_platform == 'win32'", "winrt-windows-media-ocr>=3; sys_platform == 'win32'", "winrt-windows-storage-streams>=3; sys_platform == 'win32'", "lxml"];
  const FIELD = {
    folder: {en: ['Folder Claude may read', 'Pick one folder. Claude only reads it.'],
             pt: ['Pasta que o Claude pode ler', 'Escolha uma pasta. O Claude só lê.']},
    base: {en: ['Database Claude may read', 'Pick one SQLite file. Claude only reads it.'],
           pt: ['Banco de dados que o Claude pode ler', 'Escolha um arquivo SQLite. O Claude só lê.']},
    server: {en: ['Database address', 'mysql://user@server/database (also postgresql, sqlserver, oracle). Use a user that can only SELECT.'],
             pt: ['Endereço do banco', 'mysql://usuario@servidor/banco (ou postgresql, sqlserver, oracle). Use um usuário que só possa consultar.']},
    api: {en: ['API address', 'Starts with https://. Claude only reads from it.'],
          pt: ['Endereço da API', 'Começa com https://. O Claude só lê.']},
    web: {en: ['Website address', 'Starts with https://. Claude reads only pages of this site.'],
          pt: ['Endereço do site', 'Começa com https://. O Claude lê só páginas deste site.']},
  };

  const table = Array.from({length: 256}, (_, n) => {
    for (let k = 0; k < 8; k++) n = n & 1 ? 0xedb88320 ^ (n >>> 1) : n >>> 1;
    return n >>> 0;
  });
  const crc32 = bytes => (bytes.reduce((c, b) => table[(c ^ b) & 255] ^ (c >>> 8), 0xffffffff) ^ 0xffffffff) >>> 0;

  // Zip sem compressão: poucos arquivos pequenos.
  function zip(files) {
    const text = new TextEncoder();
    const parts = [], central = [];
    let offset = 0;
    const header = (size, fields) => {
      const view = new DataView(new ArrayBuffer(size));
      let at = 0;
      for (const [bytes, value] of fields) {
        bytes === 2 ? view.setUint16(at, value, true) : view.setUint32(at, value, true);
        at += bytes;
      }
      return new Uint8Array(view.buffer);
    };
    for (const [name, content] of files) {
      const n = text.encode(name), data = text.encode(content), crc = crc32(data);
      // versão, nomes em UTF-8, sem compressão, data fixa 01/01/2026, conferência, tamanhos
      const common = [[2, 20], [2, 0x800], [2, 0], [2, 0], [2, 0x5c21], [4, crc], [4, data.length], [4, data.length], [2, n.length], [2, 0]];
      parts.push(header(30, [[4, 0x04034b50], ...common]), n, data);
      central.push(header(46, [[4, 0x02014b50], [2, 20], ...common, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]]), n);
      offset += 30 + n.length + data.length;
    }
    const size = central.reduce((s, p) => s + p.length, 0);
    const end = header(22, [[4, 0x06054b50], [2, 0], [2, 0], [2, files.length], [2, files.length], [4, size], [4, offset], [2, 0]]);
    const all = [...parts, ...central, end];
    const out = new Uint8Array(all.reduce((s, p) => s + p.length, 0));
    all.reduce((at, p) => (out.set(p, at), at + p.length), 0);
    return out;
  }

  // kind: 'folder' ou 'base'. allowed: nomes das peças marcadas. sources: textos dos .py.
  function buildPackage(kind, allowed, lang, sources) {
    const chosen = PIECES[kind].filter(p => allowed.includes(p));
    if (!chosen.length) throw new Error('nothing allowed');
    const [name, display, module] = PACKAGE[kind];
    const secret = kind === 'server' || kind === 'api';
    const deps = ['fastmcp==4.2.11', ...(kind === 'folder' ? FOLDER_DEPS : kind === 'server' ? SERVER_DEPS : kind === 'web' ? ['lxml'] : [])];
    const [title, description] = FIELD[kind][lang];
    const run = ['run', '--directory', '${__dirname}', 'src/server.py', '--pode', chosen.join(','), '--alvo', '${user_config.alvo}'];
    const manifest = {
      manifest_version: '0.4', name, display_name: display, version: '0.1.0',
      description, author: {name: 'MCPro'},
      server: {type: 'uv', entry_point: 'src/server.py',
               mcp_config: {command: 'uv', args: run, ...(secret ? {env: {MCPRO_SENHA: '${user_config.senha}'}} : {})}},
      user_config: {alvo: {type: {folder: 'directory', base: 'file', server: 'string', api: 'string', web: 'string'}[kind], title, description, required: true},
                    ...(secret ? {senha: {type: 'string', sensitive: true, required: false,
                      title: kind === 'api' ? {en: 'Access key (optional)', pt: 'Chave de acesso (opcional)'}[lang] : {en: 'Password', pt: 'Senha'}[lang],
                      description: {en: 'Kept by Claude as a secret.', pt: 'O Claude guarda como segredo.'}[lang]}} : {})},
      tools: [...chosen.map(p => ({name: TOOLS[p]})), ...(chosen.includes('ler') ? [{name: 'view_file'}] : []), {name: 'check_connection'}],
      compatibility: {platforms: ['win32', 'darwin'], runtimes: {python: '>=3.12'}},
    };
    const project = `[project]\nname = "${name}"\nversion = "0.1.0"\nrequires-python = ">=3.12"\ndependencies = ${JSON.stringify(deps)}\n`;
    return {filename: name + '.mcpb', bytes: zip([
      ['manifest.json', JSON.stringify(manifest, null, 2)],
      ['pyproject.toml', project],
      ['src/server.py', sources.server],
      [`src/${module}.py`, sources.piece],
      ...(kind !== 'folder' ? [] : EXTRAS.map(e => [`src/${e}.py`, sources.extras[e]])),
    ])};
  }

  const api = {PIECES, EXTRAS, buildPackage};
  if (typeof module !== 'undefined') module.exports = api; else root.MCPro = api;
})(this);
