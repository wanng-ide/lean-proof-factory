-- Recover the exact input goal on the synthesized have, also for tactics implemented as macros.
def guard46 (kind : String) (st : Command.State) : FrontendM Unit := do
  let mut ts : Array (ContextInfo × TacticInfo) := #[]
  for tree in st.infoState.trees do
    ts := tree.foldInfo (fun ctx node acc => match node with
      | .ofTacticInfo t => acc.push (ctx,t)
      | _ => acc) ts
  for (ctx,t) in ts do
    if !(t.stx.getArgs.any (fun a => a.isAtom && a.getAtomVal == "have")) then continue
    let some g := t.goalsBefore.head? | continue
    let some h := t.goalsAfter.head? | continue
    let some old := t.mctxBefore.findDecl? g | continue
    let before ← {ctx with mctx := t.mctxBefore}.ppGoals t.goalsBefore
    let evidence ← {ctx with mctx := t.mctxAfter}.runMetaM {} do
      h.withContext do
        for d in ← getLCtx do
          if (old.lctx.find? d.fvarId).isSome || d.userName.eraseMacroScopes.toString != "p2_bridge" then continue
          let ty ← instantiateMVars d.type
          let same ← Meta.isDefEq ty old.type
          let truth ← Meta.isDefEq ty (mkConst ``True)
          let mut hit := false
          for v in old.lctx do
            if !v.isImplementationDetail && (← Meta.isDefEq ty v.type) then hit := true
          return some <| Json.mkObj [("key",toJson kind), ("offset",toJson (lo t.stx)),
            ("same",toJson same),("assumption",toJson hit),("truth",toJson truth),
            ("goal",toJson before.pretty),("prop",toJson (← Meta.isProp ty))]
        return none
    if let some j := evidence then
      (← IO.getStdout).putStrLn ("GUARD46 " ++ j.compress)
      return
