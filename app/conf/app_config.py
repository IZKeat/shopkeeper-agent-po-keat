from dataclasses import dataclass
from pathlib import Path

from omegaconf import OmegaConf
from dotenv import load_dotenv

@dataclass
class FileConfig:
  enable:bool
  level:str
  path:str
  rotation:str
  retention:str

@dataclass
class ConsoleConfig:
  enable:bool
  level:str

@dataclass 
class LoggingConfig:
  file:FileConfig
  console:ConsoleConfig

@dataclass
class DBConfig:
  host:str
  port:int
  user:str
  password:str
  database:str

@dataclass
class QDrantConfig:
  host:str
  port:int
  embedding_size:int

@dataclass
class EmbeddingConfig:
  host:str
  port:int 
  model:str

@dataclass
class ESConfig:
  host:str
  port:int
  index_name:str

@dataclass
class LLMConfig:
  model_name:str
  api_key:str
  base_url:str

@dataclass
class AppConfig:
  logging:LoggingConfig
  db_meta:DBConfig
  db_dw:DBConfig
  qdrant:QDrantConfig
  embedding:EmbeddingConfig
  es:ESConfig
  llm:LLMConfig

CONF_DIR = Path(__file__).parent
YAML_PATH = CONF_DIR / "app_config.yaml"

def load_config():
  load_dotenv()
  Structure = OmegaConf.structured(AppConfig)
  data = OmegaConf.load(YAML_PATH)
  Merge = OmegaConf.merge(AppConfig,data)
  result  = OmegaConf.to_object(Merge)
  return result

app_config = load_config()




