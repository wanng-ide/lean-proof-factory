def hints44 (tag : String) (orig : Environment) (st : Command.State) (key : Name) : FrontendM Unit := do
  let some (.thmInfo th) := st.env.checked.get.find? key | return
  let mut hints := #[]
  let mut names := ((tag.splitOn "|").drop 1).map String.toName
  for n in th.value.getUsedConstants do
    unless names.contains n do names := names ++ [n]
  for n in names do
    if hints.size >= 14 then break
    let some decl := orig.find? n | continue
    let uname := privateToUserName n
    if uname.isInternal || uname.toString.contains "._" then continue
    if isPrivateName n && (orig.getModuleIdxFor? n).isSome then continue
    unless (← runCommandElabM <| Command.liftTermElabM (Meta.isProp decl.type)) do continue
    let md := match orig.getModuleIdxFor? n with
      | none => orig.mainModule
      | some j => orig.header.moduleNames[j.toNat]!
    try
      let ty ← runCommandElabM <| Command.liftTermElabM do
        withOptions (fun o => (o.set `pp.maxSteps 100000).set `pp.fullNames true) (Meta.ppExpr decl.type)
      hints := hints.push <| Json.mkObj [("name",toJson uname.toString),("module",toJson md.toString),
        ("signature",toJson ty.pretty),("used",toJson (th.value.getUsedConstants.contains n)),
        ("type",toJson (encodeType decl.type true))]
    catch _ => pure ()
  let out ← IO.getStdout
  out.putStrLn ("SIG44 " ++ (Json.mkObj [("kind",toJson tag),("hints",toJson hints)]).compress)


-- Extract tactic boundaries from the real pre/post metavariable contexts.
def local45 (ctx : ContextInfo) (t : TacticInfo) : IO (Array Json) := do
  let some g := t.goalsAfter.head? | return #[]
  let some prior := t.goalsBefore.head? | return #[]
  let some old := t.mctxBefore.findDecl? prior | return #[]
  {ctx with mctx := t.mctxAfter}.runMetaM {} do
    g.withContext do
      let mut entries := #[]
      for d in ← getLCtx do
        if d.isImplementationDetail || (old.lctx.find? d.fvarId).isSome then continue
        let ty ← instantiateMVars d.type
        let prop ← Meta.isProp ty
        let mut displays := #[]
        for mode in [0,1] do
          let fmt ← withOptions (fun o => Id.run do
            let mut s := o.set `pp.maxSteps 100000
            if mode > 0 then
              s := ((s.set `pp.funBinderTypes true).set `pp.numericTypes true).set `pp.coercions.types true
            if mode > 1 then s := (s.set `pp.fullNames true).set `pp.proofs true
            if mode == 3 then s := (s.set `pp.coercions false).set `pp.notation false
            return s) (Meta.ppExpr ty)
          displays := displays.push (fmt.pretty 2000)
        entries := entries.push (Json.mkObj [("name",toJson d.userName.eraseMacroScopes.toString),
          ("forms",toJson displays),("prop",toJson prop)])
      return entries

def trace45 (kind : String) (st : Command.State) (pos stop : Nat) : FrontendM Unit := do
  let mut tactics : Array (ContextInfo × TacticInfo) := #[]
  for tree in st.infoState.trees do
    tactics := tree.foldInfo (fun ctx node acc => match node with
      | .ofTacticInfo t => acc.push (ctx,t)
      | _ => acc) tactics
  let mut data := #[]
  let mut seen := #[]
  for (ctx,t) in tactics do
    let b := lo t.stx
    let e := hi t.stx
    if b < pos || b ≥ stop || e ≤ b || e > stop || t.goalsBefore.isEmpty then continue
    let hv := t.stx.getArgs.any (fun a => a.isAtom && a.getAtomVal == "have")
    if !hv && (seen.contains b || seen.size ≥ 42) then continue
    try
      let before ← {ctx with mctx := t.mctxBefore}.ppGoals t.goalsBefore
      let ds ← if hv then local45 ctx t else pure #[]
      data := data.push (Json.mkObj [("b",toJson b),("e",toJson e),("have",toJson hv),
        ("decl",toJson ds),("before",toJson before.pretty),("goals",toJson t.goalsBefore.length)])
      seen := seen.push b
    catch _ => pure ()
  let out ← IO.getStdout
  out.putStrLn ("STATE45 " ++ (Json.mkObj [("key",toJson ((kind.splitOn "|").head!)),("states",toJson data)]).compress)


-- Generalize the intervening free variables in a later goal over a prior state.
def lift46 (ctx : ContextInfo) (t : TacticInfo) (u : TacticInfo) : IO Json := do
  let some g := t.goalsBefore.head? | return Json.null
  let some h := u.goalsBefore.head? | return Json.null
  let some old := u.mctxBefore.findDecl? h | return Json.null
  {ctx with mctx := t.mctxBefore}.runMetaM {} do
    g.withContext do
      let mut xs := #[]
      let mut names := #[]
      for d in ← getLCtx do
        if d.isImplementationDetail || (old.lctx.find? d.fvarId).isSome then continue
        xs := xs.push d.toExpr
        names := names.push (if d.userName.hasMacroScopes then "_" else d.userName.toString)
      if xs.size > 9 then return Json.null
      let ty ← Meta.mkForallFVars xs (← instantiateMVars (← g.getType))
      if ty.hasExprMVar || !(← Meta.isProp ty) then return Json.null
      let same ← try Meta.isDefEq ty old.type catch _ => pure true
      let mut displays := #[]
      for mode in [0,1] do
        let fmt ← withOptions (fun o => Id.run do
          let mut s := o.set `pp.maxSteps 100000
          if mode > 0 then s := ((s.set `pp.funBinderTypes true).set `pp.numericTypes true).set `pp.coercions.types true
          if mode > 1 then s := (s.set `pp.fullNames true).set `pp.proofs true
          if mode == 3 then s := (s.set `pp.coercions false).set `pp.notation false
          return s) (Meta.ppExpr ty)
        displays := displays.push (fmt.pretty 2000)
      return Json.mkObj [("from",toJson (lo u.stx)), ("forms",toJson displays),
        ("names",toJson names), ("same",toJson same)]

def trace46 (kind : String) (st : Command.State) (pos stop : Nat) : FrontendM Unit := do
  let mut ts : Array (ContextInfo × TacticInfo) := #[]
  for tree in st.infoState.trees do
    ts := tree.foldInfo (fun ctx node acc => match node with
      | .ofTacticInfo t => acc.push (ctx,t)
      | _ => acc) ts
  let mut out := #[]
  let mut seen : Array TacticInfo := #[]
  for (ctx,t) in ts.qsort (fun a b => lo a.2.stx < lo b.2.stx) do
    let b := lo t.stx
    if b < pos || b ≥ stop || hi t.stx ≤ b || hi t.stx > stop || t.goalsBefore.isEmpty then continue
    if seen.any (fun r => lo r.stx == b) || seen.size ≥ 9 then continue
    try
      let before ← {ctx with mctx := t.mctxBefore}.ppGoals t.goalsBefore
      let mut pairs := #[]
      if t.goalsBefore.length == 1 then
        for u in seen do
          if u.goalsBefore.length != 1 then continue
          if seen.size > 3 && (lo u.stx != lo seen[1]!.stx) && lo u.stx < lo seen[seen.size-2]!.stx then continue
          try
            let one ← lift46 ctx t u
            if one != Json.null then pairs := pairs.push one
          catch _ => pure ()
      out := out.push <| Json.mkObj [("b",toJson b),("before",toJson before.pretty),
        ("goals",toJson t.goalsBefore.length), ("pairs",toJson pairs)]
      seen := seen.push t
    catch _ => pure ()
  (← IO.getStdout).putStrLn ("LIFT46 " ++ (Json.mkObj [("key",toJson kind),("states",toJson out)]).compress)


def displays48 (ty : Expr) : MetaM (Array String) := do
  let mut forms := #[]
  for mode in [0,1] do
    let f ← withOptions (fun o => Id.run do
      let mut s := o.set `pp.maxSteps 80000
      if mode > 0 then s := ((s.set `pp.numericTypes true).set `pp.coercions.types true).set `pp.funBinderTypes true
      if mode > 1 then s := ((s.set `pp.fullNames true).set `pp.proofs true).set `pp.structureInstances false
      if mode == 3 then s := (((s.set `pp.notation false).set `pp.coercions false).set `pp.explicit true).set `pp.fieldNotation false
      return s) (Meta.ppExpr ty)
    forms := forms.push (f.pretty 2500)
  return forms

def collect48 (kind : String) (st : Command.State) (pos stop : Nat) : FrontendM Unit := do
  let mut terms : Array (ContextInfo × TermInfo) := #[]
  let mut ts : Array (ContextInfo × TacticInfo) := #[]
  for tree in st.infoState.trees do
    terms := tree.foldInfo (fun ctx node acc => match node with
      | .ofTermInfo t => acc.push (ctx,t)
      | _ => acc) terms
    ts := tree.foldInfo (fun ctx node acc => match node with
      | .ofTacticInfo t => acc.push (ctx,t)
      | _ => acc) ts
  let mut sub := #[]
  let mut spans := #[]
  for (ctx,t) in terms do
    let b := lo t.stx
    let e := hi t.stx
    if b < pos || e > stop || e ≤ b+2 || e-b > 360 || t.isBinder || sub.size ≥ 9 then continue
    if spans.contains (b,e) then continue
    try
      let r ← ctx.runMetaM t.lctx do
        let expr ← instantiateMVars t.expr
        if expr.hasExprMVar || expr.hasLooseBVars || expr.isFVar || !(← Meta.isProof expr) then return none
        let ty ← instantiateMVars (← Meta.inferType expr)
        if ty.hasExprMVar || ty.hasLooseBVars then return none
        return some (← displays48 ty)
      if let some forms := r then
        sub := sub.push (Json.mkObj [("b",toJson b),("e",toJson e),("forms",toJson forms)])
        spans := spans.push (b,e)
    catch _ => pure ()
  let binders : Array Json := #[]
  (← IO.getStdout).putStrLn ("META48 " ++ (Json.mkObj [("key",toJson kind),("terms",toJson sub),("binders",toJson binders)]).compress)
