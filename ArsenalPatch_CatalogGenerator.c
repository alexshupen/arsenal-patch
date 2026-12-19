// Arsenal Patch catalog generator (Workbench plugin, ResourceManager module).
// Finds every pick-up item prefab (clothing, weapons, equipment, attachments, medical, explosives,
// throwables, drones...) in the loaded addons that no entity catalog lists, and writes
// them to $profile:ArsenalPatch_items.tsv (and what the catalogs already have to
// $profile:ArsenalPatch_before.tsv). arsenal_patch.py starts Workbench with this plugin and turns
// the list into a catalog override addon. It also works from the Resource Manager Plugins menu.
#ifdef WORKBENCH
[WorkbenchPluginAttribute(name: "Arsenal Patch: Catalog Generator", description: "List clothing/weapons missing from every entity catalog", wbModules: { "ResourceManager" }, awesomeFontCode: 0xF0CB)]
class ArsenalPatch_CatalogGenerator : ResourceManagerPlugin
{
	protected static const string OUTPUT = "$profile:ArsenalPatch_items.tsv";
	// What the catalogs already have, by arsenal item type, for the before/after comparison.
	protected static const string OUTPUT_BEFORE = "$profile:ArsenalPatch_before.tsv";

	protected ref map<string, string> m_mKnownTypes = new map<string, string>();

	// ARMBAND is not a vanilla category; a mod adds it. Use it only when the catalogs already do.
	protected bool m_bArmbandKnown;
	protected ref map<string, string> m_mKnownModes = new map<string, string>();
	protected ref map<string, ResourceName> m_mKnownRes = new map<string, ResourceName>();

	// Learned from the items the catalogs already have: the arsenal "TYPE\tMODE" for an exact set
	// of components.
	protected ref map<string, string> m_mBySignature = new map<string, string>();

	// Items the tool picked up but could not classify, for review.
	protected static const string OUTPUT_SKIPPED = "$profile:ArsenalPatch_skipped.tsv";

	// Folder names that hold parts, not whole items. A G36 handguard can carry a WeaponComponent
	// and would otherwise show up as a rifle. Magazines and ammo come with their weapon.
	protected static const ref array<string> SKIP_PATH_PARTS = {
		"_base.et", "/base_", "/core/", "/_", "/parts/", "/magazines/", "/magazine/", "/ammo/", "/proxy/",
		"/dummy/", "/test/", "/debug/", "/handguards/", "/stocks/", "/barrels/", "/receivers/",
		// Vehicle and emplacement guns and artillery are not hand-held arsenal items.
		"/heavyweapons/", "/howitzers/", "/statics/", "/turrets/", "/aircraftweapons/", "/vehweapons/",
		"/tripods/", "/cannons/", "/warheads/", "/tents/", "/food/", "/vehparts/", "/wheels/",
		// Mortars and odd "weapons" (a camera) carry a WeaponComponent and would show up as
		// launchers or machine guns. A VBIED and mine dispensers are not arsenal items.
		"/mortars/", "prefabs/weapons/misc/", "/details/", "bayonet_lug", "/cameras/", "vbied", "vulcano", "dispenser",
		"pintle", "bowmount", "coax", "mounted", "dummy", "test", "tutorial", "example", "sample"
	};

	// Props and switched-off variants that share an item's components: a map laid on a table, an
	// open medkit, a disabled optic, a mine's effect module, a vehicle's smoke launcher. Checked
	// outside Prefabs/Characters only: an "Unfolded" ushanka or an "_Open" belt is real clothing.
	protected static const ref array<string> PROP_PATH_PARTS = {
		"_disabled", "effectmodule", "_open.et", "_table", "unfolded", "map_paper", "papermap", "intelligence",
		"smokelauncher", "_dev.et"
	};

	// Item types worth adding. Others the catalogs use (VEHICLE, HELICOPTER, MORTARS) are not
	// things a player takes out of an arsenal box.
	protected static const ref array<string> ITEM_TYPES = {
		"HEADWEAR", "TORSO", "LEGS", "FOOTWEAR", "VEST_AND_WAIST", "BACKPACK", "HANDWEAR",
		"RIFLE", "SNIPER_RIFLE", "MACHINE_GUN", "PISTOL", "ROCKET_LAUNCHER",
		"EQUIPMENT", "WEAPON_ATTACHMENT", "HEAL", "EXPLOSIVES", "LETHAL_THROWABLE", "NON_LETHAL_THROWABLE",
		"RADIO_BACKPACK", "ARMBAND"
	};

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		Generate();
	}

	//------------------------------------------------------------------------------------------------
	override void RunCommandline()
	{
		Generate();
		Workbench.Exit(0);
	}

	//------------------------------------------------------------------------------------------------
	protected void Generate()
	{
		int t0 = System.GetTickCount();

		// rootPath must be empty: "Prefabs" or "Prefabs/" finds nothing.
		set<ResourceName> prefabs = new set<ResourceName>();
		SearchResourcesFilter filter = new SearchResourcesFilter();
		filter.rootPath = "";
		filter.fileExtensions = {"et"};
		filter.recursive = true;
		ResourceDatabase.SearchResources(filter, prefabs.Insert);

		set<ResourceName> confs = new set<ResourceName>();
		filter = new SearchResourcesFilter();
		filter.rootPath = "";
		filter.fileExtensions = {"conf"};
		filter.recursive = true;
		ResourceDatabase.SearchResources(filter, confs.Insert);

		// Every prefab any entity catalog already lists (merged view of all addons' overrides).
		set<string> known = new set<string>();
		m_mKnownTypes.Clear();
		m_bArmbandKnown = false;
		int catalogCount;
		foreach (ResourceName conf : confs)
		{
			if (!conf.GetPath().Contains("EntityCatalog"))
				continue;

			catalogCount++;
			CollectCatalogPrefabs(conf, known);
		}

		LearnFromCatalogs();

		int t1 = System.GetTickCount();

		FileHandle before = FileIO.OpenFile(OUTPUT_BEFORE, FileMode.WRITE);
		if (before)
		{
			foreach (string knownPath, string knownType : m_mKnownTypes)
			{
				before.WriteLine(knownPath + "\t" + knownType);
			}

			before.Close();
		}

		FileHandle file = FileIO.OpenFile(OUTPUT, FileMode.WRITE);
		if (!file)
		{
			Print("[ARSENAL_PATCH] cannot write " + OUTPUT, LogLevel.ERROR);
			return;
		}

		FileHandle skipped = FileIO.OpenFile(OUTPUT_SKIPPED, FileMode.WRITE);

		int candidates, written, noType, loadFail;
		foreach (ResourceName res : prefabs)
		{
			string path = res.GetPath();
			string lower = path;
			lower.ToLower();
			if (!IsItemFolder(lower))
				continue;

			if (HasSkipPart(lower))
				continue;

			if (known.Contains(res.GetPath()))
				continue;

			candidates++;

			Resource prefab = Resource.Load(res);
			if (!prefab || !prefab.IsValid())
			{
				loadFail++;
				continue;
			}

			IEntitySource src = SCR_BaseContainerTools.FindEntitySource(prefab);
			if (!src)
			{
				loadFail++;
				continue;
			}

			// Something you cannot pick up cannot come out of an arsenal either.
			if (!SCR_BaseContainerTools.FindComponentSource(src, InventoryItemComponent))
			{
				noType++;
				continue;
			}

			// Soldiers and vehicles have inventories too, but they are not items.
			typename entityType = src.GetClassName().ToType();
			if (entityType && (entityType.IsInherited(ChimeraCharacter) || entityType.IsInherited(Vehicle)))
			{
				noType++;
				continue;
			}

			// Magazines come with their weapon.
			if (SCR_BaseContainerTools.FindComponentSource(src, MagazineComponent))
			{
				noType++;
				continue;
			}

			string mode;
			string type = Classify(src, lower, mode);
			if (type.IsEmpty() || !ITEM_TYPES.Contains(type))
			{
				noType++;
				if (skipped)
					skipped.WriteLine(res + "\t" + type + "\t" + Signature(src));
				continue;
			}

			file.WriteLine(res + "\t" + type + "\t" + mode);
			written++;
		}

		file.Close();
		if (skipped)
			skipped.Close();

		PrintFormat("[ARSENAL_PATCH] learned %1 component sets", m_mBySignature.Count());
		PrintFormat("[ARSENAL_PATCH] prefabs %1, catalogs %2, known %3, candidates %4, written %5, no type %6, load fail %7 | scan %8 ms, classify %9 ms",
			prefabs.Count(), catalogCount, known.Count(), candidates, written, noType, loadFail, t1 - t0, System.GetTickCount() - t1);
		Print("[ARSENAL_PATCH] done -> " + OUTPUT);
	}

	//------------------------------------------------------------------------------------------------
	protected bool HasSkipPart(string lowerPath)
	{
		foreach (string part : SKIP_PATH_PARTS)
		{
			if (lowerPath.Contains(part))
				return true;
		}

		if (lowerPath.StartsWith("prefabs/characters/"))
			return false;

		foreach (string part : PROP_PATH_PARTS)
		{
			if (lowerPath.Contains(part))
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Loads the catalog the way the game does, so every addon's override of the same file is merged.
	//! Reading the file as text would only see the last addon's copy and miss the vanilla entries.
	protected void CollectCatalogPrefabs(ResourceName conf, notnull set<string> known)
	{
		Resource resource = Resource.Load(conf);
		if (!resource || !resource.IsValid())
			return;

		BaseContainer root = resource.GetResource().ToBaseContainer();
		if (!root || root.GetVarIndex("m_aEntityEntryList") < 0)
			return;

		CollectEntries(root.GetObjectArray("m_aEntityEntryList"), known);

		if (root.GetVarIndex("m_aMultiLists") < 0)
			return;

		BaseContainerList multiLists = root.GetObjectArray("m_aMultiLists");
		if (!multiLists)
			return;

		for (int i, count = multiLists.Count(); i < count; i++)
		{
			BaseContainer list = multiLists.Get(i);
			if (list && list.GetVarIndex("m_aEntities") >= 0)
				CollectEntries(list.GetObjectArray("m_aEntities"), known);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void CollectEntries(BaseContainerList entries, notnull set<string> known)
	{
		if (!entries)
			return;

		ResourceName prefab;
		for (int i, count = entries.Count(); i < count; i++)
		{
			BaseContainer entry = entries.Get(i);
			if (!entry || !entry.Get("m_sEntityPrefab", prefab) || prefab.IsEmpty())
				continue;

			known.Insert(prefab.GetPath());
			string mode;
			string type = GetArsenalType(entry, mode);
			if (!type.IsEmpty())
			{
				m_mKnownTypes.Set(prefab.GetPath(), type);
				if (type == "ARMBAND")
					m_bArmbandKnown = true;
				m_mKnownModes.Set(prefab.GetPath(), mode);
				m_mKnownRes.Set(prefab.GetPath(), prefab);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The arsenal item type of a catalog entry, or empty when it has no SCR_ArsenalItem data.
	protected string GetArsenalType(BaseContainer entry, out string mode)
	{
		mode = "DEFAULT";
		if (entry.GetVarIndex("m_aEntityDataList") < 0)
			return string.Empty;

		BaseContainerList dataList = entry.GetObjectArray("m_aEntityDataList");
		if (!dataList)
			return string.Empty;

		for (int i, count = dataList.Count(); i < count; i++)
		{
			BaseContainer data = dataList.Get(i);
			if (!data || !data.GetClassName().ToType() || !data.GetClassName().ToType().IsInherited(SCR_ArsenalItem))
				continue;

			int type;
			data.Get("m_eItemType", type);
			string name = typename.EnumToString(SCR_EArsenalItemType, type);
			if (name.IsEmpty())
				name = type.ToString();

			int itemMode;
			if (data.Get("m_eItemMode", itemMode))
			{
				mode = typename.EnumToString(SCR_EArsenalItemMode, itemMode);
				if (mode.IsEmpty())
					mode = itemMode.ToString();
			}

			return name;
		}

		return string.Empty;
	}

	//------------------------------------------------------------------------------------------------
	//! Sorted component class names of a prefab: items built the same way get the same arsenal type.
	protected string Signature(IEntitySource src)
	{
		array<string> names = {};
		for (int i, count = src.GetComponentCount(); i < count; i++)
		{
			IEntityComponentSource component = src.GetComponent(i);
			if (component)
				names.Insert(component.GetClassName());
		}

		names.Sort();
		string signature;
		foreach (int i, string name : names)
		{
			if (i > 0)
				signature += ",";

			signature += name;
		}

		return signature;
	}

	//------------------------------------------------------------------------------------------------
	//! Learns how the existing catalogs classify items, from the components of every listed prefab.
	protected void LearnFromCatalogs()
	{
		m_mBySignature.Clear();

		map<string, ref map<string, int>> bySignature = new map<string, ref map<string, int>>();

		foreach (string path, ResourceName res : m_mKnownRes)
		{
			Resource prefab = Resource.Load(res);
			if (!prefab || !prefab.IsValid())
				continue;

			IEntitySource src = SCR_BaseContainerTools.FindEntitySource(prefab);
			if (!src)
				continue;

			string value = m_mKnownTypes.Get(path) + "\t" + m_mKnownModes.Get(path);
			string signature = Signature(src);
			Count(bySignature, signature, value);
		}

		foreach (string signature, map<string, int> counts : bySignature)
		{
			m_mBySignature.Set(signature, Majority(counts, 1, 0.5));
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void Count(notnull map<string, ref map<string, int>> table, string key, string value)
	{
		map<string, int> counts = table.Get(key);
		if (!counts)
		{
			counts = new map<string, int>();
			table.Set(key, counts);
		}

		counts.Set(value, counts.Get(value) + 1);
	}

	//------------------------------------------------------------------------------------------------
	//! The most common value if it has at least minTotal samples and minShare of them, else empty.
	protected string Majority(notnull map<string, int> counts, int minTotal, float minShare)
	{
		int total, best;
		string bestValue;
		foreach (string value, int count : counts)
		{
			total += count;
			if (count > best)
			{
				best = count;
				bestValue = value;
			}
		}

		if (total < minTotal || best < total * minShare)
			return string.Empty;

		return bestValue;
	}

	//------------------------------------------------------------------------------------------------
	//! Type learned from the catalogs: an item with exactly the same components already listed.
	protected string ClassifyLearned(IEntitySource src, out string mode)
	{
		string signature = Signature(src);
		string value = m_mBySignature.Get(signature);
		if (value.IsEmpty())
			return string.Empty;

		array<string> parts = {};
		value.Split("\t", parts, false);
		mode = parts[1];
		return parts[0];
	}

	//------------------------------------------------------------------------------------------------
	//! Returns the SCR_EArsenalItemType name, or empty when the item cannot be classified.
	protected string Classify(IEntitySource src, string lowerPath, out string mode)
	{
		mode = "DEFAULT";

		// Mines and demolition charges go under Explosives, like the game's own mines.
		// Checked first: some mines carry a WeaponComponent and would read as launchers.
		if (lowerPath.Contains("/explosives/") || lowerPath.Contains("/mines/"))
			return "EXPLOSIVES";

		IEntityComponentSource cloth = SCR_BaseContainerTools.FindComponentSource(src, BaseLoadoutClothComponent);
		if (cloth)
		{
			BaseContainer area = cloth.GetObject("AreaType");
			string areaName;
			if (area)
				areaName = area.GetClassName();

			switch (areaName)
			{
				case "LoadoutHeadCoverArea": return "HEADWEAR";
				case "LoadoutJacketArea": return "TORSO";
				case "LoadoutPantsArea": return "LEGS";
				case "LoadoutBootsArea": return "FOOTWEAR";
				case "LoadoutVestArea": return "VEST_AND_WAIST";
				case "LoadoutBackpackArea": return "BACKPACK";
				case "LoadoutHandwearSlotArea": return "HANDWEAR";
			}

			// Worn gear with its own slot or none (night vision, watches, pouches, holsters, armbands,
			// helmet add-ons): the game's catalogs list these as EQUIPMENT, or ARMBAND where a mod
			// adds that category. Use what the catalogs taught us, else EQUIPMENT.
			if (lowerPath.Contains("/armbands/") && m_bArmbandKnown)
				return "ARMBAND";

			string wornLearned = ClassifyLearned(src, mode);
			if (wornLearned == "EQUIPMENT" || wornLearned == "ARMBAND")
				return wornLearned;

			mode = "DEFAULT";
			return "EQUIPMENT";
		}

		IEntityComponentSource weapon = SCR_BaseContainerTools.FindComponentSource(src, WeaponComponent);

		// Underbarrel grenade launchers are weapons too, but they mount on a rifle: the game lists
		// its own (GP-25) as an attachment.
		if (weapon && lowerPath.Contains("/attachments/"))
		{
			mode = "ATTACHMENT";
			return "WEAPON_ATTACHMENT";
		}

		if (weapon)
		{
			EWeaponType weaponType;
			weapon.Get("WeaponType", weaponType);
			mode = "WEAPON";

			switch (weaponType)
			{
				case EWeaponType.WT_RIFLE:
				{
					// The game files its hand-held grenade launchers (M79, M320) as pistols.
					if (lowerPath.Contains("/grenadelaunchers/"))
						return "PISTOL";

					return "RIFLE";
				}
				case EWeaponType.WT_SNIPERRIFLE: return "SNIPER_RIFLE";
				case EWeaponType.WT_MACHINEGUN: return "MACHINE_GUN";
				case EWeaponType.WT_HANDGUN: return "PISTOL";
				case EWeaponType.WT_ROCKETLAUNCHER: return "ROCKET_LAUNCHER";
			}

			// Grenades, mines and the like: decided below.
			mode = "DEFAULT";
		}

		// Clothing folders hold only clothing; anything else there (bodies, faction setups) is not an item.
		if (lowerPath.StartsWith("prefabs/characters/"))
			return string.Empty;

		// A learned type is kept only when the folder agrees: a map built like a smoke grenade
		// is still not a throwable.
		string learned = ClassifyLearned(src, mode);
		if (!learned.IsEmpty() && FolderAllows(learned, lowerPath))
			return learned;

		mode = "DEFAULT";
		if (lowerPath.Contains("/grenades/"))
		{
			if (lowerPath.Contains("smoke") || lowerPath.Contains("flash") || lowerPath.Contains("flare") || lowerPath.Contains("stun") || lowerPath.Contains("signal"))
				return "NON_LETHAL_THROWABLE";

			return "LETHAL_THROWABLE";
		}

		if (lowerPath.Contains("/detonators/"))
			return "EQUIPMENT";

		if (lowerPath.Contains("/medicine/") || lowerPath.Contains("/medical/"))
			return "HEAL";

		if (lowerPath.Contains("/attachments/"))
		{
			mode = "ATTACHMENT";
			return "WEAPON_ATTACHMENT";
		}

		// Weapon folders also hold launchers' rockets and other parts: only take what was named above.
		if (lowerPath.StartsWith("prefabs/weapons/") && !IsDrone(lowerPath))
			return string.Empty;

		// Anything else a player can pick up from the Items folders, and drones: plain equipment.
		return "EQUIPMENT";
	}

	//------------------------------------------------------------------------------------------------
	protected bool FolderAllows(string type, string lowerPath)
	{
		switch (type)
		{
			// An underbarrel launcher learned as a rifle is still an attachment.
			case "RIFLE":
			case "SNIPER_RIFLE":
			case "MACHINE_GUN":
			case "PISTOL":
			case "ROCKET_LAUNCHER":
				return !lowerPath.Contains("/attachments/");
			case "LETHAL_THROWABLE":
			case "NON_LETHAL_THROWABLE":
				return lowerPath.Contains("/grenades/") || lowerPath.Contains("/throwables/");
			case "EXPLOSIVES":
				return lowerPath.Contains("/explosives/") || lowerPath.Contains("/mines/") || lowerPath.Contains("/detonators/");
			case "HEAL":
				return lowerPath.Contains("/medicine/") || lowerPath.Contains("/medical/") || lowerPath.Contains("/kits/");
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsDrone(string lowerPath)
	{
		string name = lowerPath.Substring(lowerPath.LastIndexOf("/") + 1, lowerPath.Length() - lowerPath.LastIndexOf("/") - 1);
		return name.Contains("drone") || name.Contains("uav") || name.Contains("fpv");
	}

	//------------------------------------------------------------------------------------------------
	//! Where arsenal items live. Drones are taken from any folder, since mods put them in different places.
	protected bool IsItemFolder(string lowerPath)
	{
		if (lowerPath.StartsWith("prefabs/characters/") || lowerPath.StartsWith("prefabs/weapons/") || lowerPath.StartsWith("prefabs/items/"))
			return true;

		return lowerPath.StartsWith("prefabs/") && IsDrone(lowerPath);
	}
}
#endif
