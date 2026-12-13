# The README's demo. From the repository root:
#   VHS_NO_SANDBOX=true vhs docs/media/demo.tape
# It rewrites a scratch copy of the corpus case, never the case itself.
Output docs/media/demo.gif
Set Shell bash
Set FontSize 16
Set Width 1500
Set Height 900
Set Padding 18
Set TypingSpeed 45ms
Set Theme "Builtin Dark"
Hide
Type "export PS1='$ ' && D=$(mktemp -d) && cp -r bench/cases/slop_saas $D/ && cd $D && clear"
Enter
Show
Sleep 500ms
Type "aislopfixer score slop_saas"
Sleep 400ms
Enter
Sleep 4s
Type "aislopfixer slop_saas"
Sleep 400ms
Enter
Sleep 3s
Down
Sleep 900ms
Down
Sleep 900ms
Down
Sleep 1.5s
Type "f"
Sleep 4s
Type "a"
Sleep 1.5s
Type "a"
Sleep 4s
Type "q"
Sleep 1.3s
