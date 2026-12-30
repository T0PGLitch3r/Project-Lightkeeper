//! The mod menu and the custom emotes, which the player adds himself: two zips next to the folder server. server/addmenu.py looks at them and does the
//! work, here and on a console, so that both take the same files and nothing else. A copy of the source has both in it: then there is nothing to add.
use crate::game::names_in_zip;
use crate::json::Json;
use crate::mods::Problem;
use std::io;
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};

/// The two of them
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Which {
    Menu,
    Emotes,
}

impl Which {
    pub const ALL: [Which; 2] = [Which::Menu, Which::Emotes];

    /// Its name for addmenu.py, its zip, the folder where it is unpacked, and a file that is in it
    fn names(self) -> [&'static str; 4] {
        match self {
            Which::Menu => ["menu", "Lightkeeper-mod-menu.zip", "menu", "mods.py"],
            Which::Emotes => ["emotes", "Lightkeeper-custom-emotes.zip", "emotemod", "emotes.py"],
        }
    }
}

#[derive(Clone)]
pub struct Menu {
    root: PathBuf,
    python: Option<PathBuf>,
}

/// A number, which our Json does not keep
fn number(text: &str, key: &str) -> Option<u32> {
    let rest = text.split_once(&format!("\"{key}\":"))?.1.trim_start();
    rest[..rest.find(|c: char| !c.is_ascii_digit()).unwrap_or(rest.len())].parse().ok()
}

impl Menu {
    pub fn new(root: &Path, python: Option<PathBuf>) -> Menu {
        Menu { root: root.into(), python }
    }

    fn text(&self, name: &str) -> Option<String> {
        std::fs::read_to_string(self.root.join(name)).ok()
    }

    /// Whether they are files of their own here
    pub fn is_apart(&self) -> bool {
        self.root.join("server/menu.json").is_file()
    }

    /// The version of the one that is added and goes with this server
    pub fn version(&self, which: Which) -> Option<String> {
        let [mod_, zip, folder, _] = which.names();
        let about = self.text(&format!("{folder}/mod.json")).filter(|_| self.root.join(zip).is_file())?;
        let ours = self.text("server/menu.json")?;
        if !(number(&ours, &format!("{mod_}_from"))?..=number(&ours, &format!("{mod_}_to"))?).contains(&number(&about, "api")?) {
            return None;
        }
        match Json::parse(&about)?.get("version") {
            Some(Json::Text(version)) => Some(version.clone()),
            _ => None,
        }
    }

    /// The versions of both, as in `Which::ALL`
    pub fn versions(&self) -> [Option<String>; 2] {
        Which::ALL.map(|which| self.version(which))
    }

    /// Whether a zip is one of them, for this version or not
    pub fn is_one(zip: &Path) -> bool {
        names_in_zip(zip).is_ok_and(|names| {
            let has = |n: &str| names.iter().any(|name| name == n);
            has("mod.json") && Which::ALL.iter().any(|which| has(which.names()[3]))
        })
    }

    fn run(&self, what: &[&std::ffi::OsStr]) -> Result<(), Problem> {
        let python = self.python.as_ref().ok_or_else(|| io::Error::other("Python 3.14"))?;
        let status = Command::new(python)
            .arg("-I")
            .arg(self.root.join("server").join("addmenu.py"))
            .args(what)
            .creation_flags(crate::CREATE_NO_WINDOW)
            .stdin(Stdio::null())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()?;
        match status.code() {
            Some(0) => Ok(()),
            Some(3) => Err(Problem::TooOld),
            Some(5) => Err(Problem::TooNew),
            Some(4) => Err(Problem::NotThisMenu),
            _ => Err(io::Error::other("addmenu.py").into()),
        }
    }

    pub fn add(&self, zip: &Path) -> Result<(), Problem> {
        if !self.is_apart() {
            return Err(Problem::Unknown);
        }
        self.run(&["add".as_ref(), zip.as_os_str()])
    }

    pub fn remove(&self, which: Which) -> Result<(), Problem> {
        self.run(&["remove".as_ref(), which.names()[0].as_ref()])
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_one_that_fits_counts() {
        let root = std::env::temp_dir().join("lightkeeper-menu-test");
        let _ = std::fs::remove_dir_all(&root);
        let menu = Menu::new(&root, None);
        let write = |name: &str, text: &str| {
            std::fs::create_dir_all(root.join(name).parent().unwrap()).unwrap();
            std::fs::write(root.join(name), text).unwrap();
        };
        assert!(!menu.is_apart() && menu.version(Which::Menu).is_none());
        write("server/menu.json", "{\"key\": \"x\", \"menu_from\": 1, \"menu_to\": 2, \"emotes_from\": 1, \"emotes_to\": 1}");
        assert!(menu.is_apart() && menu.version(Which::Menu).is_none());
        write("menu/mod.json", "{\"lightkeeper\": \"menu\", \"version\": \"v2\", \"api\": 2}");
        assert!(menu.version(Which::Menu).is_none(), "the zip was taken away");
        write("Lightkeeper-mod-menu.zip", "");
        assert_eq!(menu.version(Which::Menu).as_deref(), Some("v2"));
        write("emotemod/mod.json", "{\"lightkeeper\": \"emotes\", \"version\": \"v3\", \"api\": 1}");
        write("Lightkeeper-custom-emotes.zip", "");
        assert_eq!(menu.versions(), [Some("v2".to_string()), Some("v3".to_string())]);
        write("server/menu.json", "{\"key\": \"x\", \"menu_from\": 3, \"menu_to\": 4}");
        assert!(menu.version(Which::Menu).is_none());
        assert!(!Menu::is_one(&root.join("Lightkeeper-mod-menu.zip")) && menu.add(&root.join("Lightkeeper-mod-menu.zip")).is_err());
    }
}
