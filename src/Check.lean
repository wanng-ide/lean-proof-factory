import Lean

open Lean Elab Frontend

-- Postorder DAG. Reuse only syntactically equal nodes (including binder data).
structure Table where
  ids : ExprStructMap Nat := {}
  nodes : Array Json := #[]

partial def intern (e : Expr) : StateM Table Nat := do
  if let some n := (← get).ids.get? e then return n
  let row ← match e with
    | .app a b => do pure (toJson ("app", ← intern a, ← intern b))
    | .lam n d b bi => do pure (toJson ("lam",reprStr n,← intern d,← intern b,reprStr bi))
    | .forallE n d b bi => do pure (toJson ("forall",reprStr n,← intern d,← intern b,reprStr bi))
    | .letE n d v b nd => do pure (toJson ("let",reprStr n,← intern d,← intern v,← intern b,nd))
    | .proj n i a => do pure (toJson ("proj",reprStr n,i,← intern a))
    | .mdata md a => do pure (toJson ("md",reprStr md,← intern a))
    | atom => pure (toJson ("leaf",reprStr atom))
  let n := (← get).nodes.size
  modify fun t => {ids := t.ids.insert e n, nodes := t.nodes.push row}
  return n

def encodeType (e : Expr) (compact : Bool) : String :=
  if compact then
    let (root, t) := (intern e).run {}
    (toJson (root, t.nodes)).compress
  else reprStr e

structure Variant where
  kind : String
  code : String
  deriving FromJson

structure Target where
  id : String
  atByte : Nat
  name : String
  variants : Array Variant
  deriving FromJson

structure Job where
  stopAt : Nat
  path : String
  modName : String
  targets : Array Target
  deriving FromJson

def emit (j : Json) : IO Unit := do
  let out ← IO.getStdout
  out.putStrLn ("B4 " ++ j.compress)
  out.flush

def lo (s : Syntax) := (s.getPos?.getD 0).byteIdx
def hi (s : Syntax) := (s.getTailPos?.getD 0).byteIdx

partial def sourceName? (s : Syntax) : Option Name := Id.run do
  if s.getKind == `Lean.Parser.Command.declId then
    return some s[0].getId.eraseMacroScopes
  for arg in s.getArgs do
    if let some n := sourceName? arg then return some n
  return none

def errorsOf (ms : MessageLog) : IO (Array String) := do
  let mut errs := #[]
  for m in ms.toList do
    if m.severity == .error then
      errs := errs.push ((← m.toString).take 1300).toString
  return errs

@[extern "batch_cpu_us"] opaque cpuMicros : IO UInt64

partial def assignment? (s : Syntax) : Option Nat := Id.run do
  if s.getKind == `Lean.Parser.Command.declValSimple then
    for a in s.getArgs do
      if a.isAtom && a.getAtomVal == ":=" then return some (hi a)
  for a in s.getArgs do
    if let some n := assignment? a then return some n
  return none

def stateDump (id : String) (st : Command.State) (pos : Nat) : FrontendM Unit := do
  let mut tactics : Array (ContextInfo × TacticInfo) := #[]
  for tree in st.infoState.trees do
    tactics := tree.foldInfo (fun ctx node acc => match node with
      | .ofTacticInfo t => acc.push (ctx,t)
      | _ => acc) tactics
  let mut seen : Nat := 999999999
  let mut initial := ""
  let mut states := #[]
  let posStr := (id.splitOn ":").getLast!
  let mark := posStr.trimAscii.toString.toNat?.getD 0
  for (ctx,t) in tactics do
    let b := lo t.stx
    if b < pos || t.goalsBefore.isEmpty then continue
    try
      if b < seen then
        let g ← {ctx with mctx := t.mctxBefore}.ppGoals t.goalsBefore
        initial := g.pretty
        seen := b
      if b == mark then
        let pre ← {ctx with mctx := t.mctxBefore}.ppGoals t.goalsBefore
        let post ← {ctx with mctx := t.mctxAfter}.ppGoals t.goalsAfter
        states := states.push (Json.mkObj [("b",toJson b),("e",toJson (hi t.stx)),
          ("before",toJson pre.pretty),("after",toJson post.pretty)])
    catch _ => pure ()
  let out ← IO.getStdout
  out.putStrLn ("S8 " ++ (Json.mkObj [("id",toJson id),("initial",toJson initial),
    ("pos",toJson seen),("states",toJson states)]).compress)
  out.flush


partial def firstHave? (s : Syntax) : Option (Nat × Nat) := Id.run do
  if s.getArgs.any (fun a => a.isAtom && a.getAtomVal == "have") then return some (lo s,hi s)
  for arg in s.getArgs do
    if let some x := firstHave? arg then return some x
  return none

def report (id kind : String) (key : Name) (start stop atVal : Nat) (single : Bool)
    (orig : Environment) (cpu : UInt64) (ns : Nat) : FrontendM Unit := do
  let st ← getCommandState
  let span := firstHave? (← get).commands.back!
  let mut used := false
  let errors ← errorsOf st.messages
  let mut ok := false
  let mut typ := ""
  let mut proof := ""
  let mut axs := #[]
  let mut lemmas := #[]
  let mut deps := #[]
  let mut imported : Array (String × String) := #[]
  unless st.messages.hasErrors || orig.contains key do
    if let some (.thmInfo th) := st.env.checked.get.find? key then
      if kind == "reference" then stateDump id st atVal
      used := (th.value.find? (fun e => match e with
        | .letE n _ _ body _ => n.eraseMacroScopes.toString == (if kind == "bridge" then "bridge_fact" else "hstep") && body.hasLooseBVar 0
        | _ => false)).isSome
      axs ← runCommandElabM (collectAxioms key)
      ok := !th.value.hasSorry && axs.all (fun a => [``propext, ``Quot.sound, ``Classical.choice].contains a)
      typ := encodeType th.type true
      proof := encodeType th.value true
      for n in th.value.getUsedConstants do
        if let some (.thmInfo _) := orig.find? n then lemmas := lemmas.push n.toString
        if let some idx := orig.getModuleIdxFor? n then
          let md := orig.header.moduleNames[idx.toNat]!.toString
          if md.startsWith "OAI." || md.startsWith "Minimal." || md.startsWith "Zeta23." || md.startsWith "Physlib." || md.startsWith "PhyslibAlpha." || md.startsWith "QuantumInfo." || md.startsWith "PFR." then
            imported := imported.push (n.toString, md)
        if orig.contains n && (orig.getModuleIdxFor? n).isNone then deps := deps.push n.toString
  emit <| Json.mkObj [("id",toJson id),("kind",toJson kind),("target",toJson key.toString),
    ("start",toJson start),("end",toJson stop),("assign",toJson atVal),
    ("span",toJson span),("used",toJson used),("errors",toJson errors),("allowed",toJson ok),("single",toJson single),
    ("axioms",toJson (axs.map Name.toString)),("lemmas",toJson lemmas),("localDeps",toJson deps),("imported",toJson imported),
    ("closed",toJson typ),("proof",toJson proof),
    ("cpu_us",toJson ((← cpuMicros)-cpu).toNat),("ns",toJson ((← IO.monoNanosNow)-ns))]

def branch (id : String) (v : Variant) (key : Name) (b a : Nat) : FrontendM Unit := do
  let cpu ← cpuMicros
  let ns ← IO.monoNanosNow
  let orig := (← getCommandState).env
  let _ ← processCommand
  let cmd := (← get).commands.back!
  report id v.kind key b (hi cmd) a (lo cmd == b && hi cmd == v.code.utf8ByteSize && assignment? cmd == some a) orig cpu ns

def loop (scan : Bool) (j : Job) : FrontendM Unit := do
  let mut remaining := j.targets
  repeat
    let prior ← get
    let orig := prior.commandState.env
    let cpu ← cpuMicros
    let ns ← IO.monoNanosNow
    let done ← processCommand
    let st ← getCommandState
    let cmd := (← get).commands.back!
    if st.messages.hasErrors then throw <| IO.userError (reprStr (← errorsOf st.messages))
    if let some (.str _ sn) := sourceName? cmd then
      if let some a := assignment? cmd then
        for ci in (← st.env.getLocalConstantInfos) do
          if ci.kind != .thm || orig.contains ci.name then continue
          let .str _ short := privateToUserName ci.name | continue
          if sn != short then continue
          if scan && lo cmd < j.stopAt then
            report j.path "source" ci.name (lo cmd) (hi cmd) a true orig cpu ns
          let hits := remaining.filter (fun t => t.atByte == lo cmd && t.name == ci.name.toString)
          for t in hits do
            for v in t.variants do
              let ictx := Parser.mkInputContext (v.code ++ "\n") "Proof.lean"
              let _ ← ((branch t.id v ci.name (lo cmd) a).run {inputCtx := ictx}).run prior
          remaining := remaining.filter (fun t => !hits.any (·.id == t.id))
    let atEnd := (← get).parserState.pos.byteIdx ≥ j.stopAt
    if done || (if scan then hi cmd ≥ j.stopAt || atEnd else remaining.isEmpty) then break
    setCommandState {st with messages := {}, infoState := {enabled := true}}
    modify fun s => {s with commands := #[]}
  unless remaining.isEmpty do throw (IO.userError "targets left")
  emit <| Json.mkObj [("file",toJson j.path),("done",toJson true)]

unsafe def main (args : List String) : IO Unit := do
  initSearchPath (← findSysroot)
  let .ok jobs := Json.parse (← IO.FS.readFile args.head!) >>= fromJson? (α := Array Job)
    | throw (IO.userError "invalid jobs JSON")
  let opts := Elab.async.set (if args.contains "--defaults" then {} else if args.contains "--zeta" then relaxedAutoImplicit.set {} false else autoImplicit.set {} false) false
  let opts := (opts.set `weak.says.verify true)
  let mut cache : Option (String × Environment) := none
  for job in jobs do
    try
      let ictx := Parser.mkInputContext (← IO.FS.readFile job.path) job.path
      let (header, ps, ms) ← Parser.parseHeader ictx
      let signature := reprStr (headerToImports header)
      let (base, msgs) ← match cache with
        | some (k,env) => do
            unless k == signature do throw (IO.userError "mismatched import group")
            pure (env, ms)
        | none => do
            enableInitializersExecution
            processHeader header opts ms ictx
      if msgs.hasErrors then
        emit (Json.mkObj [("file",toJson job.path),("errors",toJson (← errorsOf msgs))])
        continue
      cache := some (signature,base)
      if base.header.moduleNames.contains job.modName.toName then
        throw (IO.userError "target imported into its own context")
      let env := base.setMainModule job.modName.toName
      let st := {Command.mkState env {} opts with infoState := {enabled := true}}
      let _ ← ((loop (args.contains "--scan") job).run {inputCtx := ictx}).run {commandState := st, parserState := ps, cmdPos := 0}
    catch e =>
      emit (Json.mkObj [("file",toJson job.path),("errors",toJson #[e.toString])])
