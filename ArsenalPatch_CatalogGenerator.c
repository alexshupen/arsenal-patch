// Arsenal Patch catalog generator (Workbench plugin, ResourceManager module).
// Finds every clothing/weapon prefab in the loaded addons that no entity catalog lists, and writes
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

	// Folder names that hold parts, not whole items. A magazine or a G36 handguard can carry a
	// WeaponComponent and would otherwise show up as a rifle.
	protected static const ref array<string> SKIP_PATH_PARTS = {
		"_base.et", "/base_", "/core/", "/_", "/parts/", "/magazines/", "/magazine/", "/attachments/",
		"/accessories/", "/ammo/", "/optics/", "/suppressors/", "/muzzles/", "/bayonets/", "/proxy/",
		"/dummy/", "/test/", "/debug/",
		// Vehicle and emplacement guns, mines and artillery are not hand-held arsenal items.
		"/heavyweapons/", "/mortars/", "/howitzers/", "/explosives/", "/statics/", "/turrets/", "/vehicles/",
		"pintle", "bowmount", "coax", "mounted", "deployable", "dummy", "test", "tutorial", "example", "sample"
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
		int catalogCount;
		foreach (ResourceName conf : confs)
		{
			if (!conf.GetPath().Contains("EntityCatalog"))
				continue;

			catalogCount++;
			CollectCatalogPrefabs(conf, known);
		}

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

		int candidates, written, noType, loadFail;
		foreach (ResourceName res : prefabs)
		{
			string path = res.GetPath();
			if (!path.StartsWith("Prefabs/Characters/") && !path.StartsWith("Prefabs/Weapons/"))
				continue;

			string lower = path;
			lower.ToLower();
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

			string mode;
			string type = Classify(src, mode);
			if (type.IsEmpty())
			{
				noType++;
				continue;
			}

			file.WriteLine(res + "\t" + type + "\t" + mode);
			written++;
		}

		file.Close();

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
			string type = GetArsenalType(entry);
			if (!type.IsEmpty())
				m_mKnownTypes.Set(prefab.GetPath(), type);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The arsenal item type of a catalog entry, or empty when it has no SCR_ArsenalItem data.
	protected string GetArsenalType(BaseContainer entry)
	{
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

			return name;
		}

		return string.Empty;
	}

	//------------------------------------------------------------------------------------------------
	//! Returns the SCR_EArsenalItemType name, or empty when the prefab is not a wearable or weapon.
	protected string Classify(IEntitySource src, out string mode)
	{
		mode = "DEFAULT";

		IEntityComponentSource cloth = SCR_BaseContainerTools.FindComponentSource(src, BaseLoadoutClothComponent);
		if (cloth)
		{
			BaseContainer area = cloth.GetObject("AreaType");
			if (!area)
				return string.Empty;

			switch (area.GetClassName())
			{
				case "LoadoutHeadCoverArea": return "HEADWEAR";
				case "LoadoutJacketArea": return "TORSO";
				case "LoadoutPantsArea": return "LEGS";
				case "LoadoutBootsArea": return "FOOTWEAR";
				case "LoadoutVestArea": return "VEST_AND_WAIST";
				case "LoadoutBackpackArea": return "BACKPACK";
				case "LoadoutHandwearSlotArea": return "HANDWEAR";
			}

			return string.Empty;
		}

		IEntityComponentSource weapon = SCR_BaseContainerTools.FindComponentSource(src, WeaponComponent);
		if (weapon)
		{
			EWeaponType weaponType;
			weapon.Get("WeaponType", weaponType);
			mode = "WEAPON";

			switch (weaponType)
			{
				case EWeaponType.WT_RIFLE: return "RIFLE";
				case EWeaponType.WT_SNIPERRIFLE: return "SNIPER_RIFLE";
				case EWeaponType.WT_MACHINEGUN: return "MACHINE_GUN";
				case EWeaponType.WT_HANDGUN: return "PISTOL";
				case EWeaponType.WT_ROCKETLAUNCHER: return "ROCKET_LAUNCHER";
			}

			return string.Empty;
		}

		return string.Empty;
	}
}
#endif
