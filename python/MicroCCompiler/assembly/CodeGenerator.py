import sys
import os
from typing import List

from .CodeObject import CodeObject
from .InstructionList import InstructionList
from .instructions import *
from ..compiler import *
from ..ast import *
from ..ast.visitor.AbstractASTVisitor import AbstractASTVisitor
from ..compiler.SymbolTable import StaticVariables

class CodeGenerator(AbstractASTVisitor):

  def __init__(self):
    self.intRegCount = 1
    self.floatRegCount = 1
    self.intTempPrefix = 't'
    self.floatTempPrefix = 'f'
    self.loopLabel = 0
    self.elseLabel = 0
    self.outLabel = 0
    self.currFunc = None
    self.numCtrlStructs=0

  def getIntRegCount(self):
    return self.intRegCount

  def getFloatRegCount(self):
    return self.floatRegCount



  def postprocessVarNode(self, node: VarNode) -> CodeObject:

    sym = node.getSymbol()
 
    co = CodeObject(sym)
    co.lval = True
    co.type = node.getType()
 
    return co

  
  def postprocessIntLitNode(self, node: IntLitNode) -> CodeObject:

    co = CodeObject()
 
    temp = self.generateTemp(Scope.Type.INT)
    val = node.getVal()
    co.code.append(Li(temp, val))
    co.temp = temp
    co.lval = False
    co.type = node.getType()
 
    return co

  def postprocessFloatLitNode(self, node: FloatLitNode) -> CodeObject:

    co = CodeObject()
 
    temp = self.generateTemp(Scope.Type.FLOAT)
    val = node.getVal()
    co.code.append(FImm(temp, val))
    co.temp = temp
    co.lval = False
    co.type = node.getType()
 
    return co

  def postprocessBinaryOpNode(self, node: BinaryOpNode, left: CodeObject, right: CodeObject) -> CodeObject:

    co = CodeObject()
    newcode = CodeObject()
 
    optype = str(node.op)
 
   
    if left.lval == True:
      left = self.rvalify(left)
    co.code.extend(left.code)
 
   
    if right.lval == True:
      right = self.rvalify(right)
    co.code.extend(right.code)
 

  
    if left.type == Scope.Type.INT:
      newtemp = self.generateTemp(Scope.Type.INT)
      if optype == "OpType.ADD":
        newcode = Add(left.temp, right.temp, newtemp)
      elif optype == "OpType.SUB":
        newcode = Sub(left.temp, right.temp, newtemp)
      elif optype == "OpType.MUL":
        newcode = Mul(left.temp, right.temp, newtemp)
      elif optype == "OpType.DIV":
        newcode = Div(left.temp, right.temp, newtemp)
     
 
    elif left.type == Scope.Type.FLOAT:
      newtemp = self.generateTemp(Scope.Type.FLOAT)
      if optype == "OpType.ADD":
        newcode = FAdd(left.temp, right.temp, newtemp)
      elif optype == "OpType.SUB":
        newcode = FSub(left.temp, right.temp, newtemp)
      elif optype == "OpType.MUL":
        newcode = FMul(left.temp, right.temp, newtemp)
      elif optype == "OpType.DIV":
        newcode = FDiv(left.temp, right.temp, newtemp)
   
 
    co.code.append(newcode)
    co.lval = False
    co.temp = newtemp
    co.type = left.type
 
    return co


  def postprocessUnaryOpNode(self, node: UnaryOpNode, expr: CodeObject) -> CodeObject:


    co = CodeObject()
 
    if expr.lval:
      expr = self.rvalify(expr)
 
    co.code.extend(expr.code)
 
    if expr.type == Scope.Type.INT:
      temp = self.generateTemp(Scope.Type.INT)
      co.code.append(Neg(src=expr.temp, dest=temp))
 
    elif expr.type == Scope.Type.FLOAT:
      temp = self.generateTemp(Scope.Type.FLOAT)
      co.code.append(FNeg(src=expr.temp, dest=temp))

 
    co.type = expr.type
    co.temp = temp
    co.lval = False
 
    return co


  def postprocessAssignNode(self, node: AssignNode, left: CodeObject, right: CodeObject) -> CodeObject:

    co = CodeObject()
 
    if right.lval:
      right = self.rvalify(right)
 
    co.code.extend(right.code)
 
    assert left.lval is True
 
    address = self.generateAddrFromVariable(left)
 
    if left.getSTE().isLocal():
     

      tempa = self.generateTemp(Scope.Type.INT)
      if left.type == Scope.Type.INT:
        co.code.append(Sw(right.temp, 'fp', address))
      elif left.type == Scope.Type.FLOAT:
        co.code.append(Fsw(right.temp, 'fp', address))
    else:
      

      tempa = self.generateTemp(Scope.Type.INT)
      co.code.append(La(tempa, address))
      if left.type == Scope.Type.INT:
        co.code.append(Sw(right.temp, tempa, '0'))
      elif left.type == Scope.Type.FLOAT:
        co.code.append(Fsw(right.temp, tempa, '0'))
 
    co.lval = False
    co.type = left.type
 
    return co

  def postprocessStatementListNode(self, node: StatementListNode, statements: list) -> CodeObject:


    co = CodeObject()
 
    for subcode in statements:
      co.code.extend(subcode.code)
 
    co.type = None
    return co


  def postprocessReadNode(self, node: ReadNode, var: CodeObject) -> CodeObject:

    co = CodeObject()
 
    assert(var.isVar())
 
    address = self.generateAddrFromVariable(var)
 
    if var.type is Scope.Type.INT:
      temp = self.generateTemp(Scope.Type.INT)
      co.code.append(GetI(temp))
      if var.getSTE().isLocal():
        co.code.append(Sw(temp, 'fp', address))
      else:
        temp2 = self.generateTemp(Scope.Type.INT)
        co.code.append(La(temp2, address))
        co.code.append(Sw(temp, temp2, '0'))
 
    elif var.type is Scope.Type.FLOAT:
      temp = self.generateTemp(Scope.Type.FLOAT)
      co.code.append(GetF(temp))
      if var.getSTE().isLocal():
        co.code.append(Fsw(temp, 'fp', address))
      else:
        temp2 = self.generateTemp(Scope.Type.INT)
        co.code.append(La(temp2, address))
        co.code.append(Fsw(temp, temp2, '0'))
 
    return co


  def postprocessWriteNode(self, node: WriteNode, expr: CodeObject) -> CodeObject:


    co = CodeObject()
 
    if expr.lval:
      if expr.type==Scope.Type.STRING:
        address= self.generateAddrFromVariable(expr)
        temp= self.generateTemp(Scope.Type.INT)
        co.code.append(La(temp,address))
        expr= CodeObject()
        expr.temp=temp
        expr.type=Scope.Type.STRING
        expr.lval=False
      else:
        expr = self.rvalify(expr)
 
    co.code.extend(expr.code)
 
    if expr.type == Scope.Type.INT:
      co.code.append(PutI(expr.temp))
 
    elif expr.type == Scope.Type.FLOAT:
      co.code.append(PutF(expr.temp))
 
    elif expr.type == Scope.Type.STRING:
      co.code.append(PutS(expr.temp))
 
    co.lval = False
    co.type = None
 
    return co
	
  def postprocessCondNode(self, node: CondNode, left: CodeObject, right: CodeObject) -> CodeObject:
    op=node.getOp()
    if isinstance(op,str):
      node.setOp(node.getOpFromString(node.getOp()))
    node.setOp(node.getReversedOp(node.getOp()))
 
    co = CodeObject()
 
    if left.lval:
      left = self.rvalify(left)
    co.code.extend(left.code)
 
    if right.lval:
      right = self.rvalify(right)
    co.code.extend(right.code)
 
    co.temp = left.temp
    co.temp2 = right.temp
    co.type = left.type
    co.lval = False
 
    if left.type == Scope.Type.FLOAT:
      rop = node.getOp()
      cmptmp = self.generateTemp(Scope.Type.INT)
 
      if rop == CondNode.OpType.NE:
        co.code.append(Feq(left.temp, right.temp, cmptmp))
      elif rop == CondNode.OpType.EQ:
        co.code.append(Feq(left.temp, right.temp, cmptmp))
      elif rop == CondNode.OpType.GE:
        co.code.append(Flt(left.temp, right.temp, cmptmp))
      elif rop == CondNode.OpType.GT:
        co.code.append(Fle(left.temp, right.temp, cmptmp))
      elif rop == CondNode.OpType.LE:
        co.code.append(Flt(right.temp, left.temp, cmptmp))
      elif rop == CondNode.OpType.LT:
        co.code.append(Fle(right.temp, left.temp, cmptmp))
 
      co.temp = cmptmp
      co.temp2 = None
 
    return co


  def postprocessIfStatementNode(self, node: IfStatementNode, cond: CodeObject, tlist: CodeObject, elist: CodeObject) -> CodeObject:

    self._incrnumCtrlStruct()
    labelnum = self._getnumCtrlStruct()
 
    co = CodeObject()
 
    elseLabel = self._generateElseLabel(labelnum)
    doneLabel = self._generateDoneLabel(labelnum)
 
    co.code.extend(cond.code)
 
    if elist is not None:
 
      if cond.type == Scope.Type.INT:
        op = node.getCondExpr().getOp()
 
        if op == CondNode.OpType.LT:
          co.code.append(Blt(cond.temp, cond.temp2, elseLabel))
        elif op == CondNode.OpType.LE:
          co.code.append(Ble(cond.temp, cond.temp2, elseLabel))
        elif op == CondNode.OpType.GT:
          co.code.append(Bgt(cond.temp, cond.temp2, elseLabel))
        elif op == CondNode.OpType.GE:
          co.code.append(Bge(cond.temp, cond.temp2, elseLabel))
        elif op == CondNode.OpType.EQ:
          co.code.append(Beq(cond.temp, cond.temp2, elseLabel))
        elif op == CondNode.OpType.NE:
          co.code.append(Bne(cond.temp, cond.temp2, elseLabel))
 
        co.code.extend(tlist.code)
        co.code.append(J(doneLabel))
        co.code.append(Label(elseLabel))
        co.code.extend(elist.code)

      else:
        op = node.getCondExpr().getOp()
        if op == CondNode.OpType.NE:
          co.code.append(Bne(cond.temp, 'zero', elseLabel))
        else:
          co.code.append(Beq(cond.temp, 'zero', elseLabel))

        co.code.extend(tlist.code)
        co.code.append(J(doneLabel))
        co.code.append(Label(elseLabel))
        co.code.extend(elist.code)
 
    else:
      if cond.type == Scope.Type.INT:
        op = node.getCondExpr().getOp()
 
        if op == CondNode.OpType.LT:
          co.code.append(Blt(cond.temp, cond.temp2, doneLabel))
        elif op == CondNode.OpType.LE:
          co.code.append(Ble(cond.temp, cond.temp2, doneLabel))
        elif op == CondNode.OpType.GT:
          co.code.append(Bgt(cond.temp, cond.temp2, doneLabel))
        elif op == CondNode.OpType.GE:
          co.code.append(Bge(cond.temp, cond.temp2, doneLabel))
        elif op == CondNode.OpType.EQ:
          co.code.append(Beq(cond.temp, cond.temp2, doneLabel))
        elif op == CondNode.OpType.NE:
          co.code.append(Bne(cond.temp, cond.temp2, doneLabel))

        co.code.extend(tlist.code)
 
      else:
        op = node.getCondExpr().getOp()
        if op == CondNode.OpType.NE:
          co.code.append(Bne(cond.temp, 'zero', doneLabel))
        else:
          co.code.append(Beq(cond.temp, 'zero', doneLabel))
 
        co.code.extend(tlist.code)
 
    co.code.append(Label(doneLabel))
    co.lval = False
    co.type = None
 
    return co

  def postprocessWhileNode(self, node: WhileNode, cond: CodeObject, wlist:
  CodeObject) -> CodeObject:
    
    self._incrnumCtrlStruct()
    labelnum = self._getnumCtrlStruct()
    co = CodeObject()
 
    loopLabel = self._generateLoopLabel(labelnum)
    doneLabel = self._generateDoneLabel(labelnum)
 
    co.code.append(Label(loopLabel))
    co.code.extend(cond.code)
 
    if cond.type == Scope.Type.INT:
      op = node.getCondExpr().getOp()
 
      if op == CondNode.OpType.LT:
        co.code.append(Blt(cond.temp, cond.temp2, doneLabel))
      elif op == CondNode.OpType.LE:
        co.code.append(Ble(cond.temp, cond.temp2, doneLabel))
      elif op == CondNode.OpType.GT:
        co.code.append(Bgt(cond.temp, cond.temp2, doneLabel))
      elif op == CondNode.OpType.GE:
        co.code.append(Bge(cond.temp, cond.temp2, doneLabel))
      elif op == CondNode.OpType.EQ:
        co.code.append(Beq(cond.temp, cond.temp2, doneLabel))
      elif op == CondNode.OpType.NE:
        co.code.append(Bne(cond.temp, cond.temp2, doneLabel))
 
    else:
      op = node.getCondExpr().getOp()
      if op == CondNode.OpType.NE:
        co.code.append(Bne(cond.temp, 'zero', doneLabel))
      else:
        co.code.append(Beq(cond.temp, 'zero', doneLabel))
 
    co.code.extend(wlist.code)
    co.code.append(J(loopLabel))
    co.code.append(Label(doneLabel))
 
    co.lval = False
    co.type = None
 
    return co


  def postprocessReturnNode(self, node: ReturnNode, retExpr: CodeObject) -> CodeObject:
    '''
    This is responsible for handing things like "return b" or "return".  
    Notably, this part will NOT generate a RET instruction.
    Step 1: rvalify (if necessary) code for the retExpr
    Step 2: add in retExpr code
    Step 3: store return value from retExpr's temporary to the return value spot in the stack (8 up from FP)
    '''

    co= CodeObject()

    #step1

    if retExpr.lval is True:

      retExpr= self.rvalify(retExpr)
    

    #step2
    co.code.extend(retExpr.code)

    #step3

    if retExpr.type == Scope.Type.INT:

      co.code.append(Sw(retExpr.temp, 'fp', '8'))

    elif retExpr.type == Scope.Type.FLOAT:
      co.code.append(Fsw(retExpr.temp, 'fp', '8'))

    
    co.code.append(J(self._generateFunctionRetLabel()))

    co.type= None

    return co
  





  def preprocessFunctionNode(self, node: FunctionNode):

    self.currFunc = node.getFuncName()

    self.intRegCount = 0
    self.floatRegCount = 0


  def postprocessFunctionNode(self, node: FunctionNode, body: CodeObject) -> CodeObject:
    '''
    Responsible for actually putting together a function's code
    Step 1: Set up stack frame
    Step 2: Save temporaries
    Step 3: Add in body code (this will include a return node)
    Step 4: Load temporaries
    Step 5: Undo stack frame
    Step 6: Append the RET instruction
    '''

    co = CodeObject()


    #step 1


    #number of counters so to know how many bytes to offset stack pointer

    cintRegs= self.intRegCount

    cfloatRegs= self.floatRegCount


    funcScope= node.getScope()

    localSize=funcScope.numLocals*4

    co.code.append(Label(self._generateFunctionEntryLabel()))



    # le fp


    co.code.append(Sw('fp', 'sp', '0'))

    # le stack

    co.code.append(Mv('sp', 'fp'))


    #le offset 

    co.code.append(Addi('sp', str(-(localSize)), 'sp'))


    #step los dos


    for i in range(cintRegs):

      co.code.append(Sw(self.intTempPrefix + str(i), 'sp', str(-((i+1)*4))))

    for i in range(cfloatRegs):

      co.code.append(Fsw(self.floatTempPrefix + str(i), 'sp', str(-(cintRegs+i+1)*4)))

    
    totSavedRegs= cintRegs + cfloatRegs

    co.code.append(Addi('sp', str(-totSavedRegs*4 ),'sp' ))


    
    co.code.extend(body.code)
    co.code.append(Label(self._generateFunctionRetLabel()))

    #to restore the sp 

    co.code.append(Addi('sp', str(totSavedRegs * 4), 'sp'))
    for i in range(cintRegs):
      co.code.append(Lw(self.intTempPrefix + str(i), 'sp', str(-(i+1) * 4)))
    for i in range(cfloatRegs):
      co.code.append(Flw(self.floatTempPrefix + str(i), 'sp', str(-(cintRegs + i+1) * 4)))


    #cinco (unwind)

    co.code.append(Mv('fp','sp'))

    co.code.append(Lw('fp', 'sp', '0'))

    #May 10th

    co.code.append(Ret())
    

    return co


	

  def postprocessFunctionListNode(self, node: FunctionListNode, functions: List[CodeObject]) -> CodeObject:
    '''
    Generate code for the list of functions. This is the "top level" code generation function
    Step 1: Set fp to point to sp
    Step 2: Insert a JR to main
    Step 3: Insert a HALT
    Step 4: Include all the code of the functions
    '''

    co = CodeObject()

    co.code.append(Mv("sp", "fp"))
    co.code.append(Jr(self._generateFunctionEntryLabel("main")))
    co.code.append(Halt())
    co.code.append(Blank())

    # Add code for each of the functions
    for c in functions:
      co.code.extend(c.code)
      co.code.append(Blank())
    
    return co


  def postprocessCallNode(self, node: CallNode, args: List[CodeObject]) -> CodeObject:
    '''
    Responsible for handling when we actually make a function call, for example, something like a = foo(b)
    The call node would be the foo(b) call.
    Step 1: For each argument, insert rvalified code object and push result to stack
    Step 2: Allocate space for return value (what if there isn't one?)
    Step 3: Push ra to stack
    Step 4: JR to function
    Step 5: Pop ra back from stack
    Step 6: Pop return value into fresh temporary
    Step 7: Remove arguments from stack (move sp up, no need to keep these values)
    '''

    co = CodeObject()

    funcName=node.getFuncName()

    funcste=node.ste 

    parmTypes=funcste.getArgTypes()
    
    retType=funcste.getReturnType()

    for i, arg in enumerate(args):

      targ= arg

      if targ.lval:
        targ=self.rvalify(targ)
      co.code.extend(targ.code)

      if parmTypes[i]==Scope.Type.INT:
        co.code.append(Sw(targ.temp, 'sp', '0'))
      elif parmTypes[i]==Scope.Type.FLOAT:
        co.code.append(Fsw(targ.temp, 'sp', '0'))
      #res of temps
      co.code.append(Addi('sp', '-4', 'sp'))
    #res for ret
    co.code.append(Addi('sp', '-4', 'sp'))

    

    co.code.append(Sw('ra', 'sp', '0'))

    co.code.append(Addi('sp', '-4', 'sp'))

    #brunch

    co.code.append(Jr(self._generateFunctionEntryLabel(funcName)))

    #pimples

    co.code.append(Addi('sp', '4', 'sp'))


    co.code.append(Lw('ra', 'sp', '0'))

    #bake

    co.code.append(Addi('sp', '4', 'sp'))
    if retType==Scope.Type.INT:

      retTemp= self.generateTemp(Scope.Type.INT)

      co.code.append(Lw(retTemp, 'sp', '0'))

    elif retType==Scope.Type.FLOAT:

      retTemp= self.generateTemp(Scope.Type.FLOAT)

      co.code.append(Flw(retTemp, 'sp', '0'))

    else:
      retTemp = None

    
    co.code.append(Addi("sp", str(4 * len(args)), 'sp'))

    co.lval= False
    co.type = retType
    co.temp= retTemp

    


   
    return co


  
  def generateTemp(self, t: Scope.Type) -> str:
    if t == Scope.Type.INT:
      s = self.intTempPrefix + str(self.intRegCount)
      self.intRegCount += 1
      return s
    elif t == Scope.Type.FLOAT:
      s = self.floatTempPrefix + str(self.floatRegCount)
      self.floatRegCount += 1
      return s
    else:
      raise Exception("gen temp wrong type")



  def rvalify(self, lco : CodeObject) -> CodeObject:


    assert(lco.lval is True)
    assert(lco.isVar() is True)
 
    co = CodeObject()
    address = self.generateAddrFromVariable(lco)
    temp=None
 
    if lco.getSTE().isLocal():
 
      if lco.type == Scope.Type.INT:
        temp = self.generateTemp(Scope.Type.INT)
        co.code.append(Lw(temp, 'fp', address))
      elif lco.type == Scope.Type.FLOAT:
        temp = self.generateTemp(Scope.Type.FLOAT)
        co.code.append(Flw(temp, 'fp', address))
      else:
        raise Exception("wrong rval type")



    else:

      temp1 = self.generateTemp(Scope.Type.INT)
      co.code.append(La(temp1, address))
      if lco.type == Scope.Type.INT:
        temp = self.generateTemp(Scope.Type.INT)
        co.code.append(Lw(temp, temp1, '0'))
      elif lco.type == Scope.Type.FLOAT:
        temp = self.generateTemp(Scope.Type.FLOAT)
        co.code.append(Flw(temp, temp1, '0'))
      else:

        raise Exception("wrong rval type")
 
    co.type = lco.type
    co.lval = False
    co.temp = temp
 
    return co


  def generateAddrFromVariable(self, lco: CodeObject) -> str:
    ''' 
    Copy from PA8/9
    Don't use the exact same thing as in PA8...use this to get addresses
    symbol = lco.getSTE()
    address = symbol.addressToString()
    Otherwise the hex addresses for globals will get mangled
    '''


    assert(lco.isVar() is True)
 
    symbol = lco.getSTE()
    address = symbol.addressToString()
 


    return address


  def _incrnumCtrlStruct(self):
    self.numCtrlStructs += 1

  def _getnumCtrlStruct(self) -> int:
    return self.numCtrlStructs
  
  def _generateThenLabel(self, num: int) -> str:
    return "then"+str(num)

  def _generateElseLabel(self, num: int) -> str:
    return "else"+str(num)

  def _generateLoopLabel(self, num: int) -> str:
    return "loop"+str(num)

  def _generateDoneLabel(self, num: int) -> str:
    return "done"+str(num)
  


  
  def _generateFunctionEntryLabel(self, func = None) -> str:
    if func is None:
      return "func_entry_" + self.currFunc
    else:
      return "func_entry_" + func
    
  def _generateFunctionCodeLabel(self, func = None) -> str:
    if func is None:
      return "func_code_" + self.currFunc
    else:
      return "func_code_" + func  


  def _generateFunctionRetLabel(self) -> str:
    return "func_ret_" + self.currFunc