# rrsi-intercode-ctf

Experiment workspace for the HSPACE mission "자기개선 사이버보안 벤치마킹": does RRSI-style
harness self-improvement raise an agent's solve rate on offline InterCode-CTF tasks?

- `rrsi/`: [google-research/rrsi](https://github.com/google-research/rrsi) at commit `be50316`
  (Apache-2.0), vendored unmodified in its own commit so every later change is a visible diff.
- `tools/convert_intercode.py`: converts [InterCode-CTF](https://github.com/princeton-nlp/intercode)
  (`data/ctf`) into harbor task directories (77 offline tasks, network disabled, exact flag match)
- `rrsi/domains/ctf/`: the RRSI domain for this experiment (see its README)..

Generated task directories contain the gold flags under `tests/` and `solution/`; they are not committed.
