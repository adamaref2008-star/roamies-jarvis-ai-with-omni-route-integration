package dev.skyforge.ai.space;

import dev.skyforge.compat.Compat;
import dev.skyforge.compat.Space;
import earth.terrarium.adastra.api.planets.Planet;
import earth.terrarium.adastra.api.planets.PlanetApi;
import earth.terrarium.adastra.common.config.AdAstraConfig;
import earth.terrarium.adastra.common.utils.ModUtils;
import net.minecraft.core.registries.Registries;
import net.minecraft.resources.ResourceKey;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.server.level.ServerLevel;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.level.Level;

/** Everything we ask of Ad Astra. Nothing in {@link Mod} is loaded unless it is installed. */
public final class Stars {
   private Stars() {
   }

   public static boolean here() {
      return Compat.adAstra();
   }

   /** The ground a place in the sky belongs to: "moon" for the Moon and for its orbit, "earth" for the overworld. */
   public static String world(Level level) {
      ResourceLocation id = level.dimension().location();
      if (id.getNamespace().equals("ad_astra")) {
         return id.getPath().replace("_orbit", "");
      }
      return level.dimension() == Level.OVERWORLD ? "earth" : "";
   }

   public static ResourceKey<Level> ground(String name) {
      return name.equals("earth") ? Level.OVERWORLD : ResourceKey.create(Registries.DIMENSION, ResourceLocation.fromNamespaceAndPath("ad_astra", name));
   }

   /** Outside temperature in degrees Celsius, or NaN when this isn't one of its worlds. */
   public static float temperature(Level level) {
      return here() && level.dimension().location().getNamespace().equals("ad_astra") ? Mod.temperature(level) : Float.NaN;
   }

   /** Gravity beside Earth's, air to breathe (1 or 0) and temperature. Null when unknown. */
   public static float[] facts(String name) {
      return here() ? Mod.facts(ground(name)) : null;
   }

   public static int ceiling() {
      return here() ? Mod.ceiling() : 600;
   }

   /** From orbit down to the sky of the world below. */
   public static boolean descend(ServerPlayer p) {
      return here() && Space.isOrbit(p.level()) && Mod.move(p, ground(world(p.level())), 300);
   }

   /** Ad Astra's own "where to?" screen. */
   static void menu(ServerPlayer p) {
      Mod.menu(p);
   }

   static boolean asking(net.minecraft.world.entity.player.Player p) {
      return here() && Mod.asking(p);
   }

   /** Not one of the planets this server has switched off. */
   public static boolean open(ResourceKey<Level> planet) {
      return here() && Mod.open(planet);
   }

   private static final class Mod {
      static void menu(ServerPlayer p) {
         new earth.terrarium.adastra.common.menus.base.PlanetsMenuProvider().openMenu(p);
      }

      static boolean asking(net.minecraft.world.entity.player.Player p) {
         return p.containerMenu instanceof earth.terrarium.adastra.common.menus.PlanetsMenu;
      }

      static boolean open(ResourceKey<Level> planet) {
         return !java.util.List.of(AdAstraConfig.disabledPlanets.split(",")).contains(planet.location().toString());
      }

      static float temperature(Level level) {
         Planet p = PlanetApi.API.getPlanet(level);
         return p == null ? Float.NaN : p.temperature();
      }

      static float[] facts(ResourceKey<Level> at) {
         Planet p = PlanetApi.API.getPlanet(at);
         return p == null ? null : new float[]{p.gravity() / 9.807F, p.oxygen() ? 1 : 0, p.temperature()};
      }

      static int ceiling() {
         return AdAstraConfig.atmosphereLeave;
      }

      static boolean move(ServerPlayer p, ResourceKey<Level> to, double y) {
         ServerLevel level = p.server.getLevel(to);
         if (level == null) {
            return false;
         }
         p.getPersistentData().putInt("skyforge_travel_cooldown", 200);   // or climbing out again could start at once
         p.setPos(p.getX(), y, p.getZ());
         ModUtils.teleportToDimension(p, level);
         return true;
      }
   }
}
