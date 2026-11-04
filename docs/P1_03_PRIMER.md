# P1-03知识讲义：从一次访问到数据库事务

2026-11-04，依据用户新补充：仅学过Python，语法和手写经验需要巩固；Flask、网络、接口及数据库没有系统学习。可以边读本讲义边写代码，不把“接触过术语”当成“已经掌握”。

## 一、程序为什么需要这三个函数

普通Python函数接收参数、执行操作、返回结果。网站后端额外要接收访问、找到处理函数，并把结果返回客户端。完整但简化的过程是：

浏览器发请求 → Flask找到路由函数 → 需要数据时业务调用get_db → 执行数据库操作 → transaction决定保存还是撤销 → 返回响应 → Flask结束上下文、调用close_db清理。

健康接口不读数据库，会跳过数据库部分。get_db并不会自己依次调用transaction和close_db；它们由业务代码和Flask分别安排。

## 二、接口、HTTP与Flask（本轮够用的范围）

| 概念 | 通俗解释 | 项目中的例子 |
| --- | --- | --- |
| 客户端/服务端 | 发出访问的一方/接收并处理的一方 | 浏览器与Python后端 |
| 请求/响应 | 客户端发来的访问内容/服务端返回的结果 | 测试client.get后取得response |
| HTTP | 双方约定的通信格式与行为 | 请求含方法/路径/可选数据，响应含状态码/响应头/响应体 |
| GET、POST | 请求方法，通常分别用来读取/提交 | GET /api/health |
| 接口 | 方法、路径、输入和输出的约定 | 不只是一段长得像网址的字符串 |
| 路由 | 把请求的方法和路径对应到处理函数 | @health_bp.get登记health_check |
| Flask | 帮Python组织请求、路由、响应等通用工作的框架 | 找到health_check并调用它 |
| JSON | 双方交换数据的文本格式 | Python字典经jsonify变成JSON；True会序列化成true |

本轮不要求先学完整网络课程；每个术语要能对应到眼前代码即可。方法名和URL本身不会自动实现业务或权限。

## 三、应用、上下文、配置与g

create_app返回一个Flask应用对象，里面登记路由和配置。current_app表示当前正在使用的应用，不是在这一行重新创建应用。

应用上下文是Flask为当前应用相关数据安排的作用范围。处理请求时会有相应上下文；测试用with app.app_context()显式建立范围。离开范围后不能继续任意使用current_app/g。

配置可先按字典读取来理解：current_app.config['DATABASE']取得数据库路径。g是当前应用上下文的临时存储对象；虽然可以全局导入名字，但每个上下文的内容不同，不是所有用户共享一条永久连接。

| 表达式 | 读取/执行什么 | 结果或用途 |
| --- | --- | --- |
| 'db' not in g | 判断是否没有保存db | 布尔值，用于决定是否新建 |
| g.db = connection | 给g的db属性赋值 | 保存连接对象引用，不是复制数据库文件 |
| g.db | 读取已保存对象 | get_db多次返回同一连接 |
| g.pop('db', None) | 取出并删除db，缺失则返回None | 清理可重复调用，第二次没有对象就返回 |
| current_app.config['DATABASE'] | 从当前应用配置读值 | 数据库文件路径字符串 |

延迟建立连接表示“业务真的需要时才创建”。仅创建应用、访问健康接口，不应打开数据库。

## 四、数据库文件、连接与事务

SQLite是数据库引擎，本地通常把数据存进一个文件。文件保存数据；连接对象是Python与它交互的通道，二者不同。sqlite3是Python标准库；本轮不用新增数据库依赖。

SQL是数据库执行的指令。execute执行指令并返回游标，fetchone从游标取一行结果。测试已经提供SQL；当前先练生命周期和事务，不必同时手写全部SQL。

| 写法 | 来源和含义 | 注意事项 |
| --- | --- | --- |
| _open_connection(path) | 已完成的工程函数，返回sqlite3.Connection | 传数据库路径，可能创建本地文件 |
| connection.execute(sql, 参数) | 执行SQL，返回游标 | 测试中的参数使用占位符绑定 |
| connection.in_transaction | 布尔属性，表示当前有无活动事务 | 属性读取没有() |
| connection.commit() | 尝试提交整组未提交修改 | 是动作，需要()；提交也可能失败 |
| connection.rollback() | 撤销当前事务中的未提交修改 | 回滚后连接仍可继续使用 |
| connection.close() | 释放连接资源 | 关闭后不能继续查询，不能代替成功提交 |

把两次写入放进同一事务，可以做到“全部成功才保存，失败就撤销这一组”。close_db不会偷偷把未提交的业务保存下来。

已提供的_open_connection还会设置sqlite3.Row（允许按列名读结果）和开启外键检查。外键要求引用的记录存在；唯一约束要求字段不重复；RETURNING让写入同时返回结果。知道用途即可，这些不是本轮额外口试内容。

## 五、Python异常语法与两个失败位置

```python
try:
    result = calculate()
except ValueError:
    report_failure()
    raise
else:
    show_result(result)
finally:
    release_resource()
```

try执行主要操作；except处理try内匹配的异常；else仅在try没有异常时执行；finally在正常和异常退出时都运行，适合释放资源。单独raise表示继续抛出原异常，不能用print或return假装业务成功。

关键：else内部新发生的异常，不会返回给前面那个except处理。因此transaction存在两个失败位置：

1. with内部业务/SQL报错：传回yield处，外层except回滚并继续抛错。
2. 业务暂时成功，else中的commit最后检查/保存时报错：需要else内部自己的try/except回滚并继续抛错。

本次失败测试使用“提交时才检查”的外键。INSERT执行时没有报错，commit才抛IntegrityError。当前代码直接在else中commit，因此异常传出但连接仍处于事务，测试得到in_transaction=True。仅仅捕获异常和真正回滚是两件事。

close_db用try/finally保证就算回滚出错也关闭连接。当前代码这一结构正确。

## 六、with、yield与装饰器

with把一组代码放在“进入时准备、结束时收尾”的范围。@contextmanager让含yield的生成器函数可以用于这种结构。

- 进入with transaction() as connection：执行yield之前的取连接、状态检查、BEGIN。
- 执行到yield connection：暂时交出连接，交给as后的变量，开始执行with内部代码。
- 内部正常结束：返回yield后面的流程，走else提交。
- 内部抛异常：异常传回yield所在位置，走包围它的except回滚。

yield不是return。return结束函数并交出结果，yield暂停后还会恢复执行；这里的管理流程正常只yield一次。骨架已给出，不要求从零发明上下文管理器。

## 七、三个函数的分工和首次Review记录

get_db只管获取/复用；transaction只管这组操作的提交/回滚，不立即关闭；Flask上下文结束时再由close_db释放连接。当前实现不支持嵌套事务，避免误提交已有事务。

本轮实际数据库测试10 passed/1 failed。get_db和close_db主要行为正确，业务异常的rollback/raise也正确；失败在commit自身出错后的回滚。learn已存在局部记录：get_db由Codex补全，不能当作开发者独立成果。

修正方向：在else内恢复一层try/except保护commit，异常时rollback后裸raise；外层业务异常处理保留。else里多缩进本身不是本次失败根因，但应随结构整理成每层4空格。

修改后按P1_03.md跑整组18项测试。讲义可同时参考，知识理解在后续代码中巩固，不因几项测试通过就认定已系统学会Flask、HTTP或数据库。

最终修正更新（2026-11-04）：开发者已经恢复else内提交失败回滚，当前learn/dev完整18项测试均通过；上面的10通过1失败及修正说明为首次Review过程。用户已确认通过后进入P1-04；知识理解继续在后续使用中巩固。
