# Starling Enhanced — Etapa 2: Fundação ARM32

## Objetivo
Preparar uma base verificável para o carregador e compilador próprios de mods ARM32 planejados para a Etapa 3. Esta etapa **não** declara que mods nativos ARM32 já carregam no jogo e não compila APKs.

## Integrado nesta etapa
- `packaging/android/starling-enhanced-mod-abis.json`: contrato de ABI com Rust target, NDK triple, classe ELF, identificador ELF e política de segurança.
- `tools/starling_mod_abi.py`: identifica a arquitetura real de uma biblioteca ELF, compara com a ABI solicitada e audita as bibliotecas `.so` dentro de um APK contra suas pastas `lib/<abi>/`.
- `tests/test_starling_mod_abi.py`: testes de ARMv7, ARM64, incompatibilidade cruzada, ELF inválido e cabeçalho big-endian.

## Uso
```sh
python3 tools/starling_mod_abi.py elf caminho/para/libexemplo.so
python3 tools/starling_mod_abi.py elf caminho/para/libexemplo.so --abi armeabi-v7a
python3 tools/starling_mod_abi.py apk caminho/para/starling-enhanced-arm32.apk
python3 -m unittest discover -s tests -p 'test_starling_mod_abi.py' -v
```
Código de saída diferente de zero indica erro de leitura, ELF inválido ou incompatibilidade de arquitetura.

## Decisões técnicas
- Uma biblioteca ARM64 nunca é tratada como ARM32 nem convertida automaticamente.
- Shaders e recursos que não são ELF terão validação própria na Etapa 4.
- O compilador futuro deverá usar `armv7-linux-androideabi` e o NDK triple `armv7a-linux-androideabi`, com dependências da mesma ABI.
- O carregador futuro deverá validar a arquitetura antes de `dlopen`, reportar dependências ausentes e impedir que um mod de ABI errada derrube a inicialização.
- O caminho atual de build dinâmico continua restrito ao ARM64. Não habilitamos `prefer-dynamic` no ARM32 nesta etapa.

## Fora do escopo
Compilar mods/APKs, carregar `.so` de mods ARM32 no jogo, portar bibliotecas ARM64, implementar o novo carregador/compilador (Etapa 3), corrigir shaders (Etapa 4) ou corrigir o suporte ARM64 (Etapa 5).

## Limite dos testes
Os testes unitários validam detecção e rejeição de ABI. Não substituem build Android, teste em dispositivo nem execução real de mods.
