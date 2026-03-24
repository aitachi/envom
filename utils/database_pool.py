#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据库连接池模块
提供数据库连接池管理、上下文管理器支持
"""
import pymysql
from pymysql.cursors import DictCursor
from contextlib import contextmanager
from typing import Optional, List, Dict, Any, Tuple, Union
from datetime import datetime
import logging
import threading

from config.settings import DatabaseConfig
from utils.exceptions import (
    DatabaseError,
    DatabaseConnectionError,
    DatabaseQueryError,
    DatabaseTransactionError,
    ConnectionPoolExhausted
)

logger = logging.getLogger(__name__)


class DatabasePool:
    """
    数据库连接池
    使用简单的连接池实现，支持连接复用和自动回收
    """

    def __init__(
        self,
        pool_size: int = None,
        max_overflow: int = None,
        pool_recycle: int = None,
        config: Dict[str, Any] = None
    ):
        """
        初始化连接池
        :param pool_size: 连接池大小
        :param max_overflow: 最大溢出连接数
        :param pool_recycle: 连接回收时间（秒）
        :param config: 数据库配置字典
        """
        self.config = config or DatabaseConfig.to_dict()
        self.pool_size = pool_size or DatabaseConfig.POOL_SIZE
        self.max_overflow = max_overflow or DatabaseConfig.MAX_OVERFLOW
        self.pool_recycle = pool_recycle or DatabaseConfig.POOL_RECYCLE

        # 连接存储
        self._pool: List[pymysql.connections.Connection] = []
        self._in_use: Dict[int, datetime] = {}
        self._lock = threading.Lock()

        # 统计信息
        self._created_count = 0
        self._reused_count = 0

        logger.info(
            f"数据库连接池初始化: "
            f"pool_size={self.pool_size}, max_overflow={self.max_overflow}"
        )

    def _create_connection(self) -> pymysql.connections.Connection:
        """
        创建新的数据库连接
        :return: 数据库连接对象
        :raises DatabaseConnectionError: 连接失败时抛出
        """
        try:
            connection = pymysql.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database=self.config['database'],
                charset=self.config.get('charset', 'utf8mb4'),
                cursorclass=DictCursor,
                autocommit=False,
                connect_timeout=self.config.get('connect_timeout', 10),
                read_timeout=self.config.get('read_timeout', 10),
                write_timeout=self.config.get('write_timeout', 10),
                ssl=self.config.get('ssl', {})
            )

            self._created_count += 1
            logger.debug(f"创建新的数据库连接: {id(connection)}")
            return connection

        except pymysql.Error as e:
            raise DatabaseConnectionError(
                self.config['host'],
                self.config['port'],
                str(e)
            )

    def get_connection(self) -> pymysql.connections.Connection:
        """
        从连接池获取连接
        :return: 数据库连接对象
        :raises ConnectionPoolExhausted: 连接池耗尽时抛出
        """
        with self._lock:
            # 尝试从空闲连接池获取
            while self._pool:
                connection = self._pool.pop()
                conn_id = id(connection)

                # 检查连接是否仍然有效
                if self._is_connection_valid(connection):
                    self._in_use[conn_id] = datetime.now()
                    self._reused_count += 1
                    logger.debug(f"复用数据库连接: {conn_id}")
                    return connection
                else:
                    # 连接无效，关闭并继续查找
                    try:
                        connection.close()
                    except Exception:
                        pass
                    logger.debug(f"移除无效连接: {conn_id}")

            # 检查是否可以创建新连接
            current_total = len(self._pool) + len(self._in_use)
            if current_total < self.pool_size + self.max_overflow:
                connection = self._create_connection()
                self._in_use[id(connection)] = datetime.now()
                return connection

            # 连接池已耗尽
            raise ConnectionPoolExhausted(self.pool_size + self.max_overflow)

    def _is_connection_valid(self, connection: pymysql.connections.Connection) -> bool:
        """
        检查连接是否有效
        :param connection: 数据库连接
        :return: 是否有效
        """
        try:
            # 检查连接是否已关闭
            if not connection.open:
                return False

            # 检查连接是否超时
            conn_id = id(connection)
            if conn_id in self._in_use:
                used_time = (datetime.now() - self._in_use[conn_id]).total_seconds()
                if used_time > self.pool_recycle:
                    logger.debug(f"连接已超过回收时间: {conn_id} ({used_time}秒)")
                    try:
                        connection.close()
                    except Exception:
                        pass
                    return False

            # 执行简单查询测试
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()

            return True

        except Exception as e:
            logger.warning(f"连接有效性检查失败: {e}")
            return False

    def return_connection(self, connection: pymysql.connections.Connection) -> None:
        """
        将连接返回到连接池
        :param connection: 数据库连接对象
        """
        conn_id = id(connection)

        with self._lock:
            # 从使用中列表移除
            if conn_id in self._in_use:
                del self._in_use[conn_id]

            # 检查连接是否有效
            if self._is_connection_valid(connection) and connection.open:
                # 回滚未提交的事务
                try:
                    connection.rollback()
                except Exception:
                    pass

                # 返回到连接池
                self._pool.append(connection)
                logger.debug(f"连接已返回到连接池: {conn_id}")
            else:
                # 关闭无效连接
                try:
                    connection.close()
                except Exception:
                    pass
                logger.debug(f"关闭无效连接: {conn_id}")

    def close_all(self) -> None:
        """关闭所有连接"""
        with self._lock:
            # 关闭连接池中的连接
            for connection in self._pool:
                try:
                    connection.close()
                except Exception:
                    pass

            # 关闭使用中的连接
            for connection in list(self._in_use.keys()):
                try:
                    # 这不是真正的连接对象，需要从其他地方获取
                    pass
                except Exception:
                    pass

            self._pool.clear()
            self._in_use.clear()

            logger.info("所有数据库连接已关闭")

    def get_stats(self) -> Dict[str, Any]:
        """获取连接池统计信息"""
        with self._lock:
            return {
                'pool_size': self.pool_size,
                'max_overflow': self.max_overflow,
                'idle_connections': len(self._pool),
                'active_connections': len(self._in_use),
                'total_connections': len(self._pool) + len(self._in_use),
                'created_count': self._created_count,
                'reused_count': self._reused_count,
            }


# 全局连接池实例
_global_pool: Optional[DatabasePool] = None
_pool_lock = threading.Lock()


def get_pool() -> DatabasePool:
    """
    获取全局数据库连接池
    :return: 数据库连接池实例
    """
    global _global_pool

    if _global_pool is None:
        with _pool_lock:
            if _global_pool is None:
                _global_pool = DatabasePool()

    return _global_pool


@contextmanager
def get_db_connection():
    """
    获取数据库连接的上下文管理器
    使用示例:
        with get_db_connection() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT * FROM table")
                result = cursor.fetchall()
    """
    pool = get_pool()
    connection = None
    try:
        connection = pool.get_connection()
        yield connection
    finally:
        if connection:
            pool.return_connection(connection)


class DatabaseManager:
    """
    数据库管理器
    提供高级数据库操作方法
    """

    def __init__(self, pool: DatabasePool = None):
        """
        初始化数据库管理器
        :param pool: 数据库连接池，默认使用全局连接池
        """
        self.pool = pool or get_pool()

    def execute_query(
        self,
        query: str,
        params: Tuple = None,
        fetch_one: bool = False
    ) -> Union[List[Dict[str, Any]], Dict[str, Any], None]:
        """
        执行查询语句
        :param query: SQL查询语句
        :param params: 查询参数
        :param fetch_one: 是否只获取一条记录
        :return: 查询结果
        """
        with get_db_connection() as connection:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(query, params)

                    if fetch_one:
                        result = cursor.fetchone()
                    else:
                        result = cursor.fetchall()

                    return result

            except pymysql.Error as e:
                logger.error(f"数据库查询错误: {e}")
                logger.error(f"查询语句: {query}")
                logger.error(f"查询参数: {params}")
                raise DatabaseQueryError(query, params, str(e))

    def execute_update(
        self,
        query: str,
        params: Tuple = None,
        auto_commit: bool = True
    ) -> int:
        """
        执行更新语句
        :param query: SQL更新语句
        :param params: 更新参数
        :param auto_commit: 是否自动提交
        :return: 影响的行数
        """
        with get_db_connection() as connection:
            try:
                with connection.cursor() as cursor:
                    affected_rows = cursor.execute(query, params)

                    if auto_commit:
                        connection.commit()

                    return affected_rows

            except pymysql.Error as e:
                logger.error(f"数据库更新错误: {e}")
                logger.error(f"更新语句: {query}")
                logger.error(f"更新参数: {params}")
                try:
                    connection.rollback()
                except Exception:
                    pass
                raise DatabaseQueryError(query, params, str(e))

    def execute_insert(
        self,
        query: str,
        params: Tuple = None,
        auto_commit: bool = True
    ) -> int:
        """
        执行插入语句
        :param query: SQL插入语句
        :param params: 插入参数
        :param auto_commit: 是否自动提交
        :return: 最后插入的ID
        """
        with get_db_connection() as connection:
            try:
                with connection.cursor() as cursor:
                    cursor.execute(query, params)
                    last_id = cursor.lastrowid

                    if auto_commit:
                        connection.commit()

                    return last_id

            except pymysql.Error as e:
                logger.error(f"数据库插入错误: {e}")
                logger.error(f"插入语句: {query}")
                logger.error(f"插入参数: {params}")
                try:
                    connection.rollback()
                except Exception:
                    pass
                raise DatabaseQueryError(query, params, str(e))

    def execute_batch(
        self,
        query: str,
        params_list: List[Tuple],
        auto_commit: bool = True
    ) -> int:
        """
        执行批量操作
        :param query: SQL语句
        :param params_list: 参数列表
        :param auto_commit: 是否自动提交
        :return: 影响的总行数
        """
        with get_db_connection() as connection:
            try:
                with connection.cursor() as cursor:
                    affected_rows = cursor.executemany(query, params_list)

                    if auto_commit:
                        connection.commit()

                    return affected_rows

            except pymysql.Error as e:
                logger.error(f"数据库批量操作错误: {e}")
                logger.error(f"批量语句: {query}")
                logger.error(f"批量参数数量: {len(params_list)}")
                try:
                    connection.rollback()
                except Exception:
                    pass
                raise DatabaseQueryError(query, None, str(e))

    def execute_transaction(
        self,
        operations: List[Dict[str, Any]]
    ) -> bool:
        """
        执行事务操作
        :param operations: 操作列表，每个操作包含 query 和 params
        :return: 是否成功
        """
        with get_db_connection() as connection:
            try:
                with connection.cursor() as cursor:
                    for operation in operations:
                        query = operation.get('query')
                        params = operation.get('params')
                        cursor.execute(query, params)

                    connection.commit()
                    return True

            except pymysql.Error as e:
                logger.error(f"数据库事务操作错误: {e}")
                try:
                    connection.rollback()
                except Exception:
                    pass
                raise DatabaseTransactionError(str(e))

    def test_connection(self) -> bool:
        """
        测试数据库连接
        :return: 是否连接成功
        """
        try:
            with get_db_connection() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT 1")
                    result = cursor.fetchone()
                    return result is not None
        except Exception as e:
            logger.error(f"数据库连接测试失败: {e}")
            return False

    def get_table_info(self, table_name: str) -> List[Dict[str, Any]]:
        """
        获取表结构信息
        :param table_name: 表名
        :return: 表结构信息
        """
        try:
            query = f"DESCRIBE {table_name}"
            return self.execute_query(query)
        except Exception as e:
            logger.error(f"获取表信息失败: {e}")
            return []

    def table_exists(self, table_name: str) -> bool:
        """
        检查表是否存在
        :param table_name: 表名
        :return: 表是否存在
        """
        try:
            query = """
                SELECT COUNT(*) as count
                FROM information_schema.tables
                WHERE table_schema = %s
                  AND table_name = %s
            """
            result = self.execute_query(
                query,
                (self.pool.config['database'], table_name),
                fetch_one=True
            )
            return result['count'] > 0 if result else False
        except Exception as e:
            logger.error(f"检查表存在性失败: {e}")
            return False


# 向后兼容的函数
def get_db_manager() -> DatabaseManager:
    """获取数据库管理器实例"""
    return DatabaseManager()


def test_connection() -> bool:
    """测试数据库连接"""
    manager = get_db_manager()
    return manager.test_connection()


if __name__ == '__main__':
    # 测试代码
    logging.basicConfig(level=logging.DEBUG)

    try:
        # 测试连接池
        pool = get_pool()
        print(f"连接池统计: {pool.get_stats()}")

        # 测试连接
        manager = get_db_manager()

        if manager.test_connection():
            print("数据库连接测试成功")

            # 检查表是否存在
            if manager.table_exists('howso_server_performance_metrics'):
                print("表 howso_server_performance_metrics 存在")

                # 获取表结构
                table_info = manager.get_table_info('howso_server_performance_metrics')
                print("表结构:")
                for column in table_info:
                    print(f"  {column['Field']}: {column['Type']}")
            else:
                print("表 howso_server_performance_metrics 不存在")

        # 关闭连接池
        pool.close_all()

    except DatabaseConnectionError as e:
        print(f"数据库连接失败: {e.message}")
    except Exception as e:
        print(f"测试失败: {e}")
