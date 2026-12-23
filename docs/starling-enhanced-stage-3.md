# Starling Enhanced — Etapa 3: Mod Compiler ARM32 e ecossistema

## Pesquisa e arquitetura escolhida

O repositório já contém `tools/android_native_sdk.py`, que prepara o workspace nativo e compila pacotes
`.smod` com `--abi`. O `packaging/android/build_apk.py` define `armeabi-v7a` como
`armv7-linux-androideabi` e `armv7a-linux-androideabi`. A implementação desta etapa cria uma interface
própria e uma política ARM32 explícita sobre esse backend testado pelo projeto, em vez de duplicar Rust,
Cargo, linker ou NDK. Referências técnicas: Android NDK ABI guide e Rust Android target support.

## Implementado nesta etapa

- `tools/starling_modc.py` (`starling-modc`): CLI própria para criar projetos, validar manifests,
  empacotar `.smod`, preparar o workspace e chamar `android_native_sdk.py` exclusivamente para
  `armeabi-v7a`.
- `new`: cria a estrutura inicial de um mod Rust.
- `validate`: verifica estrutura, id, nome do pacote Cargo, dependência da API e pins do jogo.
- `pack`: produz um `.smod` com caminhos seguros.
- `prepare`: chama a preparação do workspace nativo do jogo.
- `check` / `build`: chama o backend nativo com ABI fixa ARM32. `build` acrescenta metadados de ABI
  e hashes SHA-256 ao resultado.
- `mods/starling-enhanced-catalog/index.json`: catálogo ARM32 inicialmente vazio, com canal oficial
  controlado pelos mantenedores e canal comunitário desabilitado até existir revisão e verificação.
- Documentação e testes de scaffolding, validação, empacotamento e recusa de IDs/pins inválidos.

## Limites importantes

- O compilador usa Rust/Cargo/NDK; não é um compilador de linguagem novo nem converte `.so` ARM64 em ARM32.
- A compilação nativa real exige Android NDK, Rust com `rust-src`, `cargo-ndk`, SDK do Android e o
  checkout/build exato do jogo. Não foi executada neste ambiente porque o usuário reservou a compilação
  do APK para a Etapa 6 e não temos um ambiente Android NDK completo aqui.
- `android_native_sdk.py` e o loader do jogo continuam sendo o backend upstream. A CLI não prova que
  o `.so` gerado será carregado com sucesso no Redmi A3.
- O template é um ponto inicial; hooks disponíveis dependem do SDK e do build pin exato. Não prometemos
  compatibilidade universal.
- A interface visual da aba de mods e o fluxo de submissão pública ainda não foram conectados ao launcher.
  O catálogo define agora o contrato de publicação, não uma tela funcional.
- Shaders ficam fora desta etapa (Etapa 4); melhorias de mods ARM64 ficam na Etapa 5.

## Uso

```sh
python3 tools/starling_modc.py new example_mod --name "Example Mod" --out ~/StarlingMods/example_mod
python3 tools/starling_modc.py validate ~/StarlingMods/example_mod
# Depois de definir o pin exato do jogo:
python3 tools/starling_modc.py pack ~/StarlingMods/example_mod --out ~/StarlingMods/dist/example_mod.smod
python3 tools/starling_modc.py prepare
python3 tools/starling_modc.py check --out ~/StarlingMods/check ~/StarlingMods/dist/example_mod.smod
python3 tools/starling_modc.py build --out ~/StarlingMods/build ~/StarlingMods/dist/example_mod.smod
```

`check` e `build` executam a cadeia de compilação nativa ARM32; não são executados automaticamente.
`build` produz bibliotecas para o ABI ARM32 e metadados para auditoria. A validação em dispositivo continua
obrigatória antes de publicar qualquer mod.

## Continuação: Etapa 3.1

A integração com o runtime Android e as verificações de saída ARM32 estão em `starling-enhanced-stage-3-1.md` e `tools/starling_stage31.py`.
